"""Password hashing (scrypt) and signed session cookies."""
import hashlib
import hmac
import secrets

from fastapi import Depends, HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from . import config, db

COOKIE = "max_session"
SESSION_SECONDS = 12 * 3600
_serializer = URLSafeTimedSerializer(config.SECRET_KEY, salt="max-session")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
    return hmac.compare_digest(digest.hex(), digest_hex)


def make_token(user_id: int) -> str:
    return _serializer.dumps({"uid": user_id})


def create_user(username: str, full_name: str, role: str, password: str) -> int:
    with db.session() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, full_name, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (username.strip().lower(), full_name.strip(), role, hash_password(password), db.now()),
        )
        db.audit(conn, "user_created", detail={"username": username, "role": role})
        return cur.lastrowid


def current_user(request: Request) -> dict:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Please sign in")
    try:
        data = _serializer.loads(token, max_age=SESSION_SECONDS)
    except BadSignature:
        raise HTTPException(401, "Session expired - please sign in again")
    with db.session() as conn:
        row = conn.execute("SELECT id, username, full_name, role FROM users WHERE id = ?", (data["uid"],)).fetchone()
    if not row:
        raise HTTPException(401, "Unknown user")
    return dict(row)


def require_supervisor(user: dict = Depends(current_user)) -> dict:
    if user["role"] not in ("supervisor", "admin"):
        raise HTTPException(403, "Only supervisors can approve or reject recommendations")
    return user
