import json
import secrets
from datetime import datetime, timezone
from pathlib import Path

USERS_FILE = Path("/vol/auth/users.json")
PASS_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _load_db() -> dict:
    if not USERS_FILE.exists():
        return {"users": {}}
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))


def _save_db(db: dict) -> None:
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    USERS_FILE.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")


def _gen_username(existing: dict) -> str:
    for _ in range(100):
        cand = f"no14-{secrets.randbelow(900) + 100}"
        if cand not in existing:
            return cand
    return f"no14-{secrets.token_hex(3)}"


def _gen_password(length: int = 6) -> str:
    return "".join(secrets.choice(PASS_ALPHABET) for _ in range(length))


def create_user(quota: int = 3, note: str = "") -> dict:
    db = _load_db()
    username = _gen_username(db["users"])
    password = _gen_password(6)
    record = {
        "username": username,
        "password": password,
        "quota": max(0, int(quota)),
        "used": 0,
        "active": True,
        "note": note.strip()[:60],
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    db["users"][username] = record
    _save_db(db)
    return record


def list_users() -> list[dict]:
    db = _load_db()
    users = list(db["users"].values())
    users.sort(key=lambda u: u.get("created_at", ""), reverse=True)
    return users


def verify_user(username: str, password: str) -> dict | None:
    db = _load_db()
    uname = username.strip().lower()
    pwd = password.strip().upper()
    user = db["users"].get(uname)
    if not user or not user.get("active", True):
        return None
    if user.get("password", "").upper() != pwd:
        return None
    return user


def consume_quota(username: str) -> dict:
    db = _load_db()
    uname = username.strip().lower()
    user = db["users"].get(uname)
    if not user:
        raise KeyError("Kullanici bulunamadi.")
    user["used"] = int(user.get("used", 0)) + 1
    _save_db(db)
    return user


def update_user(username: str, quota: int | None = None, active: bool | None = None, note: str | None = None) -> dict | None:
    db = _load_db()
    uname = username.strip().lower()
    user = db["users"].get(uname)
    if not user:
        return None
    if quota is not None:
        user["quota"] = max(0, int(quota))
    if active is not None:
        user["active"] = bool(active)
    if note is not None:
        user["note"] = note.strip()[:60]
    _save_db(db)
    return user


def delete_user(username: str) -> bool:
    db = _load_db()
    uname = username.strip().lower()
    if uname not in db["users"]:
        return False
    del db["users"][uname]
    _save_db(db)
    return True