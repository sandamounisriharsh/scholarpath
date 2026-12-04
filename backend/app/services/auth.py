from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Optional
import uuid

from app.db.database import Database, utc_now_iso
from app.db.models import AuthResponse, UserOut


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


def _hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = _hash_password(password, salt_hex=salt_hex)
    return hmac.compare_digest(candidate, stored_hash)


class AuthService:
    """Handles user registration, password verification, and HMAC bearer tokens."""

    def __init__(self, db: Database, secret_override: str = "") -> None:
        self.db = db
        self._secret = secret_override.strip() or self._load_or_create_secret()

    def _load_or_create_secret(self) -> str:
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT value FROM app_metadata WHERE key = 'auth_secret'"
            ).fetchone()
            if row is not None:
                return row["value"]
            secret = secrets.token_hex(32)
            conn.execute(
                "INSERT INTO app_metadata (key, value) VALUES ('auth_secret', ?)",
                (secret,),
            )
            return secret

    def _create_token(self, user_id: str, student_id: str) -> str:
        payload = {
            "sub": user_id,
            "sid": student_id,
            "exp": int(time.time()) + TOKEN_TTL_SECONDS,
        }
        payload_b64 = base64.urlsafe_b64encode(
            json.dumps(payload, separators=(",", ":")).encode("utf-8")
        ).decode("ascii").rstrip("=")
        sig = hmac.new(
            self._secret.encode("utf-8"),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
        return f"{payload_b64}.{sig_b64}"

    def verify_token(self, token: str) -> Optional[UserOut]:
        try:
            payload_b64, sig_b64 = token.strip().split(".", 1)
        except ValueError:
            return None

        expected_sig = hmac.new(
            self._secret.encode("utf-8"),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_b64):
            return None

        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        try:
            payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        except Exception:
            return None

        if int(payload.get("exp", 0)) < int(time.time()):
            return None

        user_id = payload.get("sub")
        if not user_id:
            return None

        with self.db.session() as conn:
            row = conn.execute(
                "SELECT id, email, name, student_id, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return UserOut(**dict(row)) if row is not None else None

    def register(self, name: str, email: str, password: str) -> AuthResponse:
        clean_name = name.strip()
        clean_email = email.strip().lower()
        if not clean_name:
            raise ValueError("Name cannot be empty.")
        if not EMAIL_RE.match(clean_email):
            raise ValueError("Please enter a valid email address.")

        now = utc_now_iso()
        user_id = str(uuid.uuid4())
        student_id = f"student-{uuid.uuid4().hex[:12]}"
        pw_hash = _hash_password(password)

        with self.db.session() as conn:
            existing = conn.execute(
                "SELECT id FROM users WHERE email = ?",
                (clean_email,),
            ).fetchone()
            if existing is not None:
                raise FileExistsError("An account with this email already exists.")

            conn.execute(
                """
                INSERT INTO students (id, name, target_roles_json, skills_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (student_id, clean_name, "[]", "[]", now),
            )
            conn.execute(
                """
                INSERT INTO users (id, email, name, password_hash, student_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, clean_email, clean_name, pw_hash, student_id, now),
            )

        user = UserOut(
            id=user_id,
            email=clean_email,
            name=clean_name,
            student_id=student_id,
            created_at=now,
        )
        return AuthResponse(
            access_token=self._create_token(user_id=user_id, student_id=student_id),
            user=user,
        )

    def login(self, email: str, password: str) -> Optional[AuthResponse]:
        clean_email = email.strip().lower()
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT id, email, name, password_hash, student_id, created_at FROM users WHERE email = ?",
                (clean_email,),
            ).fetchone()
        if row is None or not _verify_password(password, row["password_hash"]):
            return None

        user = UserOut(
            id=row["id"],
            email=row["email"],
            name=row["name"],
            student_id=row["student_id"],
            created_at=row["created_at"],
        )
        return AuthResponse(
            access_token=self._create_token(user_id=user.id, student_id=user.student_id),
            user=user,
        )
