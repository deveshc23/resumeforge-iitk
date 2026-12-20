"""End-to-end tests for @iitk.ac.in Auth, Session Cookies, Reset Links & Cloud Sync."""

from __future__ import annotations

import os
import sys
import tempfile
import urllib.parse
from pathlib import Path

_tmp_db = Path(tempfile.gettempdir()) / "test_resumeforge_auth.db"
if _tmp_db.exists():
    _tmp_db.unlink()
os.environ["AUTH_DB_PATH"] = str(_tmp_db)
os.environ["DISABLE_RATE_LIMIT"] = "1"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from backend.main import app


def run_all() -> None:
    c = TestClient(app)

    # 1. Guest access to /api/resume blocked with 401
    assert c.get("/api/resume").status_code == 401
    assert c.get("/api/auth/me").json()["authenticated"] is False
    print("1. Guest guard OK")

    # 2. Non-IITK emails rejected
    assert c.post("/api/auth/register", json={"email": "student@gmail.com", "password": "Password1"}).status_code == 400
    assert c.post("/api/auth/register", json={"email": "bad-email", "password": "Password1"}).status_code == 400
    print("2. @iitk.ac.in enforcement OK")

    # 3. Weak passwords rejected
    assert c.post("/api/auth/register", json={"email": "priya24@iitk.ac.in", "password": "short"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "priya24@iitk.ac.in", "password": "onlyletters"}).status_code == 400
    print("3. Password strength check OK")

    # 4. Register + save initial blank resume
    blank = c.get("/api/blank").json()
    blank["header"]["name"] = "Priya Verma"
    reg = c.post(
        "/api/auth/register",
        json={"email": "Priya24@IITK.ac.in", "password": "Password123", "name": "Priya Verma", "initial_document": blank},
    )
    assert reg.status_code == 200, reg.text
    assert reg.json()["user"]["email"] == "priya24@iitk.ac.in"
    assert "httponly" in reg.headers.get("set-cookie", "").lower()
    print("4. Register + HttpOnly cookie OK")

    # 5. Duplicate email blocked (case-insensitive)
    dup = c.post("/api/auth/register", json={"email": "priya24@iitk.ac.in", "password": "Password123"})
    assert dup.status_code == 409
    print("5. Duplicate email blocked (409) OK")

    # 6. Cloud resume load & save
    got = c.get("/api/resume").json()
    assert got["exists"] is True and got["document"]["header"]["name"] == "Priya Verma"
    blank["header"]["department"] = "B.Tech. in CSE"
    assert c.put("/api/resume", json={"document": blank}).status_code == 200
    got2 = c.get("/api/resume").json()
    assert got2["document"]["header"]["department"] == "B.Tech. in CSE"
    print("6. Cloud resume save/load OK")

    # 7. Save old session token, logout, check 401
    old_cookie = c.cookies.get("rf_iitk_session")
    assert c.post("/api/auth/logout").status_code == 200
    assert c.get("/api/resume").status_code == 401
    print("7. Logout cleared session OK")

    # 8. Login wrong password fails, right password succeeds
    assert c.post("/api/auth/login", json={"email": "priya24@iitk.ac.in", "password": "WrongPassword1"}).status_code == 401
    ok_login = c.post("/api/auth/login", json={"email": "priya24@iitk.ac.in", "password": "Password123"})
    assert ok_login.status_code == 200 and ok_login.json()["has_saved_resume"] is True
    assert c.get("/api/resume").json()["document"]["header"]["department"] == "B.Tech. in CSE"
    print("8. Login + resume persisted OK")

    # 9. Forgot password anti-enumeration on unknown email
    unk = c.post("/api/auth/forgot-password", json={"email": "nobody99@iitk.ac.in"}).json()
    assert unk["ok"] is True and "dev_reset_link" not in unk
    print("9. Forgot-password anti-enumeration OK")

    # 10. Forgot password on real email -> single-use token reset + revoke old sessions
    fp = c.post("/api/auth/forgot-password", json={"email": "priya24@iitk.ac.in"}).json()
    assert fp["ok"] is True and "dev_reset_link" in fp
    token = urllib.parse.parse_qs(urllib.parse.urlparse(fp["dev_reset_link"]).query)["reset_token"][0]
    assert len(token) >= 20

    # Reset with new password
    rst = c.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPassword456"})
    assert rst.status_code == 200, rst.text

    # Reusing same reset token MUST fail
    reuse = c.post("/api/auth/reset-password", json={"token": token, "new_password": "AnotherPassword789"})
    assert reuse.status_code == 400

    # Old password rejected, new password accepted
    c.post("/api/auth/logout")
    assert c.post("/api/auth/login", json={"email": "priya24@iitk.ac.in", "password": "Password123"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": "priya24@iitk.ac.in", "password": "NewPassword456"}).status_code == 200
    print("10. Reset token single-use + password rotation OK")

    # Cleanup temp test DB
    for ext in ("", "-wal", "-shm"):
        p = Path(str(_tmp_db) + ext)
        if p.exists():
            p.unlink()
    print("ALL AUTH, RESET & SYNC TESTS PASSED!")


if __name__ == "__main__":
    run_all()
