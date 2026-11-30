import io

from fastapi.testclient import TestClient
from PIL import Image

from app import auth
from app.main import app


def _png() -> bytes:
    buf = io.BytesIO(); Image.new("RGB", (40, 30), (200, 200, 200)).save(buf, "PNG"); return buf.getvalue()


def _login(c: TestClient, u: str, p: str):
    r = c.post("/api/login", json={"username": u, "password": p}); assert r.status_code == 200, r.text


def test_full_review_and_approval_flow():
    with TestClient(app, base_url="https://testserver") as worker, TestClient(app, base_url="https://testserver") as sup, \
         TestClient(app, base_url="https://testserver") as other:
        auth.create_user("worker2", "Other Worker", "worker", "password123")
        _login(worker, "worker", "worker"); _login(sup, "supervisor", "supervisor"); _login(other, "worker2", "password123")

        r = worker.post("/api/reviews", data={"title": "Roof SWMS", "doc_type": "swms", "jurisdiction": "SA",
                                              "industry": "Construction", "work_description": "Roof sheets from EWP"},
                        files=[("files", ("swms.txt", b"SWMS: wear harness", "text/plain")),
                               ("files", ("roof.png", _png(), "image/png"))])
        assert r.status_code == 200, r.text
        rid = r.json()["id"]

        data = worker.get(f"/api/reviews/{rid}").json()  # background task already ran in TestClient
        assert data["review"]["status"] == "pending_approval"
        recs = data["recommendations"]; assert len(recs) == 5
        assert data["review"]["can_decide"] is False
        assert other.get(f"/api/reviews/{rid}").status_code == 403  # privacy between workers

        url = lambda rec: f"/api/reviews/{rid}/recommendations/{rec['id']}/decision"
        assert worker.post(url(recs[0]), json={"decision": "approved"}).status_code == 403
        assert sup.post(url(recs[0]), json={"decision": "rejected", "comment": "no"}).status_code == 400
        assert sup.post(url(recs[0]), json={"decision": "rejected",
                        "comment": "Edge protection already installed by builder - see photo"}).status_code == 200
        assert sup.post(url(recs[1]), json={"decision": "approved_with_changes", "comment": "Drill on Monday"}).status_code == 200
        for rec in recs[2:]:
            assert sup.post(url(rec), json={"decision": "approved"}).status_code == 200

        data = worker.get(f"/api/reviews/{rid}").json()
        assert data["review"]["status"] == "closed"
        assert data["recommendations"][0]["supervisor_comment"].startswith("Edge protection")
        assert sup.post(url(recs[0]), json={"decision": "approved"}).status_code == 400  # closed is final
        actions = [a["action"] for a in data["audit"]]
        assert "recommendation_rejected" in actions and "review_closed" in actions

        r = worker.post(f"/api/reviews/{rid}/chat", data={"message": "Why is a harness not enough?"},
                        files={"attachment": ("site.png", _png(), "image/png")})
        assert r.status_code == 200 and "Demo mode" in r.json()["answer"]
        assert len(worker.get(f"/api/reviews/{rid}").json()["chat"]) == 2


def test_supervisor_cannot_approve_own_upload():
    with TestClient(app, base_url="https://testserver") as sup:
        _login(sup, "supervisor", "supervisor")
        rid = sup.post("/api/reviews", data={"title": "My THA", "doc_type": "tha", "jurisdiction": "VIC"},
                       files=[("files", ("tha.txt", b"steps", "text/plain"))]).json()["id"]
        data = sup.get(f"/api/reviews/{rid}").json()
        assert data["review"]["can_decide"] is False and data["review"]["self_approval_blocked"] is True
        rec = data["recommendations"][0]
        assert sup.post(f"/api/reviews/{rid}/recommendations/{rec['id']}/decision", json={"decision": "approved"}).status_code == 403


def test_input_validation():
    with TestClient(app, base_url="https://testserver") as c:
        assert c.get("/api/reviews").status_code == 401
        _login(c, "worker", "worker")
        bad_type = c.post("/api/reviews", data={"title": "x", "doc_type": "contract", "jurisdiction": "SA"},
                          files=[("files", ("a.txt", b"x", "text/plain"))])
        assert bad_type.status_code == 400
        bad_file = c.post("/api/reviews", data={"title": "x", "doc_type": "swms", "jurisdiction": "SA"},
                          files=[("files", ("a.exe", b"x", "application/octet-stream"))])
        assert bad_file.status_code == 400
        assert c.get("/api/users").status_code == 403
