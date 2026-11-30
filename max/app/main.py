"""Max - KRS Solutions health and safety advisor. FastAPI app: uploads, reviews, approvals, chat."""
import json
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import auth, config, db, extract, knowledge, reviewer
from .auth import current_user, require_supervisor

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("max")

DECISIONS = {"approved", "approved_with_changes", "rejected"}


@asynccontextmanager
async def lifespan(_app):
    startup()
    yield


def startup() -> None:
    db.init()
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if config.SECRET_KEY == "dev-only-change-me" and not config.DEMO_MODE:
        log.warning("MAX_SECRET_KEY is not set - set it before deploying.")
    if config.DEMO_MODE:
        _seed_demo_users()


app = FastAPI(title="Max - WHS advisor by KRS Solutions", lifespan=lifespan)


def _seed_demo_users() -> None:
    with db.session() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            return
    auth.create_user("worker", "Demo Worker", "worker", "worker")
    auth.create_user("supervisor", "Demo Supervisor", "supervisor", "supervisor")
    auth.create_user("admin", "Demo Admin", "admin", "admin")
    log.info("Demo users created: worker/worker, supervisor/supervisor, admin/admin")


# ---------- pure rules (unit tested) ----------

def validate_decision(decision: str, comment: str | None) -> str:
    """Returns the cleaned comment or raises ValueError."""
    if decision not in DECISIONS:
        raise ValueError("Decision must be approved, approved_with_changes or rejected")
    comment = (comment or "").strip()
    if decision == "rejected" and len(comment) < config.MIN_REJECTION_COMMENT:
        raise ValueError(f"A rejection needs a comment of at least {config.MIN_REJECTION_COMMENT} characters explaining why, so the worker understands the decision")
    if decision == "approved_with_changes" and not comment:
        raise ValueError("Describe the changes you are approving")
    return comment


def can_view(user: dict, review: dict) -> bool:
    return user["role"] in ("supervisor", "admin") or review["created_by"] == user["id"]


# ---------- helpers ----------

def _review_or_404(conn, review_id: int, user: dict) -> dict:
    row = conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Review not found")
    review = dict(row)
    if not can_view(user, review):
        raise HTTPException(403, "You can only view reviews you uploaded")
    return review


def _files(conn, review_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM files WHERE review_id = ? ORDER BY id", (review_id,))]


def _recs(conn, review_id: int) -> list[dict]:
    rows = conn.execute(
        """SELECT r.*, u.full_name AS decided_by_name FROM recommendations r
           LEFT JOIN users u ON u.id = r.decided_by WHERE review_id = ? ORDER BY r.id""",
        (review_id,),
    )
    out = []
    for r in rows:
        d = dict(r)
        d["data"] = json.loads(d.pop("data_json"))
        out.append(d)
    return out


async def _save_upload(conn, review_id: int, upload: UploadFile, user_id: int) -> dict:
    media_type = extract.media_type_for(upload.filename or "upload")
    data = await upload.read()
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(413, f"{upload.filename} is larger than {config.MAX_FILE_MB} MB")
    if not data:
        raise HTTPException(400, f"{upload.filename} is empty")
    folder = config.UPLOAD_DIR / str(review_id)
    folder.mkdir(parents=True, exist_ok=True)
    safe_name = f"{secrets.token_hex(8)}{Path(upload.filename).suffix.lower()}"
    (folder / safe_name).write_bytes(data)
    stored = str(Path("uploads") / str(review_id) / safe_name)
    kind = extract.kind_for(media_type)
    cur = conn.execute(
        "INSERT INTO files (review_id, original_name, stored_path, media_type, kind, uploaded_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (review_id, upload.filename, stored, media_type, kind, user_id, db.now()),
    )
    return {"id": cur.lastrowid, "original_name": upload.filename, "stored_path": stored, "media_type": media_type, "kind": kind}


def run_review(review_id: int) -> None:
    """Background job: call Max and store the result and recommendations."""
    with db.session() as conn:
        review = dict(conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone())
        files = _files(conn, review_id)
    try:
        result = reviewer.review(review, files)
    except Exception as e:  # stored for the user; details in the log
        log.exception("review %s failed", review_id)
        msg = str(e) if isinstance(e, reviewer.ReviewError) else "Unexpected error while reviewing. Please retry."
        with db.session() as conn:
            conn.execute("UPDATE reviews SET status = 'failed', error = ? WHERE id = ?", (msg, review_id))
            db.audit(conn, "review_failed", review_id=review_id, detail=msg)
        return

    recs = result.get("recommendations", []) if result.get("in_scope") else []
    status = "pending_approval" if recs else ("out_of_scope" if not result.get("in_scope") else "closed")
    with db.session() as conn:
        conn.execute(
            "UPDATE reviews SET status = ?, overall_rating = ?, result_json = ?, error = NULL, demo = ?, closed_at = ? WHERE id = ?",
            (status, result.get("overall_rating"), json.dumps(result), int(config.DEMO_MODE),
             db.now() if status != "pending_approval" else None, review_id),
        )
        conn.execute("DELETE FROM recommendations WHERE review_id = ?", (review_id,))
        for i, rec in enumerate(recs, 1):
            conn.execute(
                "INSERT INTO recommendations (review_id, ref, data_json) VALUES (?, ?, ?)",
                (review_id, rec.get("ref") or f"R{i}", json.dumps(rec)),
            )
        db.audit(conn, "review_completed", review_id=review_id,
                 detail={"status": status, "recommendations": len(recs), "rating": result.get("overall_rating")})


# ---------- auth ----------

class LoginIn(BaseModel):
    username: str
    password: str


@app.post("/api/login")
def login(body: LoginIn, response: Response):
    with db.session() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (body.username.strip().lower(),)).fetchone()
        if not row or not auth.verify_password(body.password, row["password_hash"]):
            db.audit(conn, "login_failed", detail={"username": body.username})
            raise HTTPException(401, "Incorrect username or password")
        db.audit(conn, "login", user_id=row["id"])
    response.set_cookie(auth.COOKIE, auth.make_token(row["id"]), httponly=True, samesite="lax",
                        max_age=auth.SESSION_SECONDS, secure=not config.DEMO_MODE)
    return {"id": row["id"], "username": row["username"], "full_name": row["full_name"], "role": row["role"]}


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie(auth.COOKIE)
    return {"ok": True}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return {**user, "demo_mode": config.DEMO_MODE}


@app.get("/api/options")
def options():
    return {**knowledge.options(), "demo_mode": config.DEMO_MODE, "max_file_mb": config.MAX_FILE_MB,
            "allowed_extensions": sorted(config.ALLOWED_EXTENSIONS), "min_rejection_comment": config.MIN_REJECTION_COMMENT}


# ---------- users (admin) ----------

class UserIn(BaseModel):
    username: str
    full_name: str
    role: str
    password: str


@app.get("/api/users")
def list_users(user: dict = Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    with db.session() as conn:
        return [dict(r) for r in conn.execute("SELECT id, username, full_name, role, created_at FROM users ORDER BY role, full_name")]


@app.post("/api/users")
def add_user(body: UserIn, user: dict = Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    if body.role not in ("worker", "supervisor", "admin"):
        raise HTTPException(400, "Role must be worker, supervisor or admin")
    if len(body.password) < 10:
        raise HTTPException(400, "Password must be at least 10 characters")
    try:
        uid = auth.create_user(body.username, body.full_name, body.role, body.password)
    except Exception:
        raise HTTPException(400, "That username is already taken")
    return {"id": uid}


# ---------- reviews ----------

@app.get("/api/reviews")
def list_reviews(user: dict = Depends(current_user)):
    sql = """SELECT r.id, r.title, r.doc_type, r.jurisdiction, r.status, r.overall_rating, r.created_at, r.demo,
                    u.full_name AS created_by_name, r.created_by,
                    (SELECT COUNT(*) FROM recommendations x WHERE x.review_id = r.id) AS rec_total,
                    (SELECT COUNT(*) FROM recommendations x WHERE x.review_id = r.id AND x.status = 'pending') AS rec_pending
             FROM reviews r JOIN users u ON u.id = r.created_by"""
    with db.session() as conn:
        if user["role"] in ("supervisor", "admin"):
            rows = conn.execute(sql + " ORDER BY r.id DESC")
        else:
            rows = conn.execute(sql + " WHERE r.created_by = ? ORDER BY r.id DESC", (user["id"],))
        return [dict(r) for r in rows]


@app.post("/api/reviews")
async def create_review(
    background: BackgroundTasks,
    title: str = Form(...),
    doc_type: str = Form(...),
    jurisdiction: str = Form(...),
    industry: str = Form(""),
    work_description: str = Form(""),
    files: list[UploadFile] = File(...),
    user: dict = Depends(current_user),
):
    if doc_type not in knowledge.doc_type_codes():
        raise HTTPException(400, "Choose a document type Max can review")
    if jurisdiction not in knowledge.jurisdiction_codes():
        raise HTTPException(400, "Choose an Australian jurisdiction")
    if not files or len(files) > config.MAX_FILES_PER_REVIEW:
        raise HTTPException(400, f"Attach between 1 and {config.MAX_FILES_PER_REVIEW} files")
    for f in files:
        try:
            extract.media_type_for(f.filename or "")
        except extract.UnsupportedFile as e:
            raise HTTPException(400, str(e))

    with db.session() as conn:
        cur = conn.execute(
            """INSERT INTO reviews (title, doc_type, jurisdiction, industry, work_description, status, created_by, created_at)
               VALUES (?, ?, ?, ?, ?, 'processing', ?, ?)""",
            (title.strip()[:200], doc_type, jurisdiction, industry.strip()[:200], work_description.strip()[:4000], user["id"], db.now()),
        )
        review_id = cur.lastrowid
        saved = [await _save_upload(conn, review_id, f, user["id"]) for f in files]
        db.audit(conn, "review_submitted", user_id=user["id"], review_id=review_id,
                 detail={"files": [s["original_name"] for s in saved], "doc_type": doc_type, "jurisdiction": jurisdiction})
    background.add_task(run_review, review_id)
    return {"id": review_id, "status": "processing"}


@app.post("/api/reviews/{review_id}/retry")
def retry_review(review_id: int, background: BackgroundTasks, user: dict = Depends(current_user)):
    with db.session() as conn:
        review = _review_or_404(conn, review_id, user)
        if review["status"] != "failed":
            raise HTTPException(400, "Only failed reviews can be retried")
        conn.execute("UPDATE reviews SET status = 'processing', error = NULL WHERE id = ?", (review_id,))
        db.audit(conn, "review_retried", user_id=user["id"], review_id=review_id)
    background.add_task(run_review, review_id)
    return {"ok": True}


@app.get("/api/reviews/{review_id}")
def get_review(review_id: int, user: dict = Depends(current_user)):
    with db.session() as conn:
        review = _review_or_404(conn, review_id, user)
        creator = conn.execute("SELECT full_name FROM users WHERE id = ?", (review["created_by"],)).fetchone()
        chat = [dict(r) for r in conn.execute(
            """SELECT c.id, c.role, c.content, c.created_at, c.attachment_file_id, u.full_name AS name
               FROM chat_messages c LEFT JOIN users u ON u.id = c.user_id WHERE review_id = ? ORDER BY c.id""",
            (review_id,))]
        audit = [dict(r) for r in conn.execute(
            """SELECT a.action, a.detail, a.created_at, u.full_name AS name FROM audit_log a
               LEFT JOIN users u ON u.id = a.user_id WHERE review_id = ? ORDER BY a.id""",
            (review_id,))]
        files = _files(conn, review_id)
        recs = _recs(conn, review_id)
    review["result"] = json.loads(review.pop("result_json")) if review.get("result_json") else None
    review["created_by_name"] = creator["full_name"] if creator else ""
    is_sup = user["role"] in ("supervisor", "admin")
    review["can_decide"] = is_sup and review["status"] == "pending_approval" and (
        config.ALLOW_SELF_APPROVAL or review["created_by"] != user["id"])
    review["self_approval_blocked"] = is_sup and not config.ALLOW_SELF_APPROVAL and review["created_by"] == user["id"]
    return {"review": review, "files": [{k: f[k] for k in ("id", "original_name", "media_type", "kind", "created_at")} for f in files],
            "recommendations": recs, "chat": chat, "audit": audit}


class DecisionIn(BaseModel):
    decision: str
    comment: str | None = None


@app.post("/api/reviews/{review_id}/recommendations/{rec_id}/decision")
def decide(review_id: int, rec_id: int, body: DecisionIn, user: dict = Depends(require_supervisor)):
    try:
        comment = validate_decision(body.decision, body.comment)
    except ValueError as e:
        raise HTTPException(400, str(e))
    with db.session() as conn:
        review = _review_or_404(conn, review_id, user)
        if review["status"] != "pending_approval":
            raise HTTPException(400, "This review is closed - decisions can no longer be changed")
        if review["created_by"] == user["id"] and not config.ALLOW_SELF_APPROVAL:
            raise HTTPException(403, "You uploaded this review, so another supervisor must approve it")
        rec = conn.execute("SELECT * FROM recommendations WHERE id = ? AND review_id = ?", (rec_id, review_id)).fetchone()
        if not rec:
            raise HTTPException(404, "Recommendation not found")
        conn.execute(
            "UPDATE recommendations SET status = ?, supervisor_comment = ?, decided_by = ?, decided_at = ? WHERE id = ?",
            (body.decision, comment or None, user["id"], db.now(), rec_id),
        )
        db.audit(conn, f"recommendation_{body.decision}", user_id=user["id"], review_id=review_id,
                 detail={"ref": rec["ref"], "previous": rec["status"], "comment": comment})
        pending = conn.execute("SELECT COUNT(*) FROM recommendations WHERE review_id = ? AND status = 'pending'", (review_id,)).fetchone()[0]
        if pending == 0:
            conn.execute("UPDATE reviews SET status = 'closed', closed_at = ? WHERE id = ?", (db.now(), review_id))
            db.audit(conn, "review_closed", user_id=user["id"], review_id=review_id)
    return {"ok": True, "pending": pending}


@app.post("/api/reviews/{review_id}/chat")
async def chat(review_id: int, message: str = Form(...), attachment: UploadFile | None = File(None),
               user: dict = Depends(current_user)):
    message = message.strip()
    if not message:
        raise HTTPException(400, "Type a question for Max")
    with db.session() as conn:
        review = _review_or_404(conn, review_id, user)
        if not review.get("result_json"):
            raise HTTPException(400, "Max can answer questions once the review is complete")
        att = None
        if attachment is not None and attachment.filename:
            try:
                att = await _save_upload(conn, review_id, attachment, user["id"])
            except extract.UnsupportedFile as e:
                raise HTTPException(400, str(e))
        history = [dict(r) for r in conn.execute(
            """SELECT c.role, c.content, u.full_name AS name FROM chat_messages c
               LEFT JOIN users u ON u.id = c.user_id WHERE review_id = ? ORDER BY c.id""", (review_id,))]
        conn.execute(
            "INSERT INTO chat_messages (review_id, user_id, role, content, attachment_file_id, created_at) VALUES (?, ?, 'user', ?, ?, ?)",
            (review_id, user["id"], message, att["id"] if att else None, db.now()),
        )
        files = [f for f in _files(conn, review_id) if not att or f["id"] != att["id"]]
        recs = _recs(conn, review_id)
    try:
        answer = reviewer.chat(review, files, json.loads(review["result_json"]), recs, history, message, att)
    except reviewer.ReviewError as e:
        answer = f"Sorry - {e}"
    with db.session() as conn:
        conn.execute(
            "INSERT INTO chat_messages (review_id, user_id, role, content, created_at) VALUES (?, NULL, 'assistant', ?, ?)",
            (review_id, answer, db.now()),
        )
        db.audit(conn, "chat_question", user_id=user["id"], review_id=review_id,
                 detail={"attachment": att["original_name"] if att else None})
    return {"answer": answer}


@app.get("/api/files/{file_id}")
def get_file(file_id: int, user: dict = Depends(current_user)):
    with db.session() as conn:
        f = conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()
        if not f:
            raise HTTPException(404, "File not found")
        _review_or_404(conn, f["review_id"], user)
    return FileResponse(config.DATA_DIR / f["stored_path"], media_type=f["media_type"], filename=f["original_name"])


app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="static")
