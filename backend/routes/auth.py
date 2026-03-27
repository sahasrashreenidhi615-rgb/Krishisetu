import re
import secrets

import bcrypt
import pymysql
from flask import Blueprint, current_app, request, session

from db import DBConnectionError, get_db_connection


auth_bp = Blueprint("auth", __name__)


def _json_ok(message: str, **data):
    payload = {"success": True, "message": message}
    if data:
        payload["data"] = data
    return payload


def _json_error(message: str, error: str, status_code: int = 400, **extra):
    payload = {"success": False, "message": message, "error": error}
    if extra:
        payload["data"] = extra
    return payload, status_code


def _required_fields(data: dict, fields: list[str]) -> list[str]:
    missing = []
    for f in fields:
        v = data.get(f, None)
        if v is None:
            missing.append(f)
            continue
        if isinstance(v, str) and not v.strip():
            missing.append(f)
    return missing


def _is_valid_email(email: str) -> bool:
    # Lightweight email validation
    return bool(re.fullmatch(r"[^@]+@[^@]+\.[^@]+", str(email or "").strip()))


def _ensure_otp_column_exists(conn):
    """
    Ensures `users.otp` column exists for OTP flow.
    Does not require schema changes outside this module.
    """
    db_name = current_app.config.get("MYSQL_DB") or current_app.config.get("DB_NAME") or "agriculture_db"
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' AND COLUMN_NAME='otp'
            """,
            (db_name,),
        )
        row = cur.fetchone() or {}
        if int(row.get("cnt") or 0) > 0:
            return

        # If not present, add column.
        cur.execute("ALTER TABLE users ADD COLUMN otp VARCHAR(6) NULL")


def _ensure_username_unique_index(conn):
    """
    Best-effort: ensure username behaves as a unique identifier.
    """
    try:
        with conn.cursor() as cur:
            cur.execute("ALTER TABLE users ADD UNIQUE KEY uq_users_username (username)")
    except pymysql.MySQLError:
        # Ignore if index already exists or cannot be created.
        pass


@auth_bp.post("/register")
def register():
    """
    Register + create OTP.
    Inserts: username, email, password (bcrypt hash), otp, user_role
    """
    data = request.get_json(silent=True) or {}
    missing = _required_fields(data, ["username", "email", "password", "user_role"])
    if missing:
        return _json_error("Missing required fields", "VALIDATION_ERROR", 400, missing=missing)

    username = str(data["username"]).strip()
    email = str(data["email"]).strip().lower()
    password = str(data["password"])
    role = str(data["user_role"]).strip()

    if not _is_valid_email(email):
        return _json_error("Invalid email format", "INVALID_EMAIL", 400)

    if len(password) < 6:
        return _json_error("Password must be at least 6 characters", "INVALID_PASSWORD", 400)

    if role not in ("Farmer", "Expert"):
        return _json_error("Role must be Farmer or Expert", "INVALID_ROLE", 400)

    otp = f"{secrets.randbelow(1000000):06d}"
    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    try:
        conn = get_db_connection()
        _ensure_otp_column_exists(conn)
        _ensure_username_unique_index(conn)

        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM users WHERE email=%s LIMIT 1", (email,))
            if cur.fetchone():
                return _json_error("Email already exists", "EMAIL_EXISTS", 409)

            cur.execute(
                """
                INSERT INTO users (username, email, password, otp, user_role)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (username, email, pw_hash, otp, role),
            )

        # OTP delivery is intentionally abstracted (only "sent" message returned).
        return _json_ok("OTP sent", username=username, email=email), 201

    except DBConnectionError as e:
        return _json_error("DB connection failed", "DB_CONNECTION_FAILED", 500, detail=str(e))
    except pymysql.MySQLError as e:
        return _json_error("Database error", "DB_ERROR", 500, detail=str(e))
    except Exception as e:
        return _json_error("Unexpected error", "UNEXPECTED_ERROR", 500, detail=str(e))


@auth_bp.post("/verify-otp")
def verify_otp():
    data = request.get_json(silent=True) or {}
    missing = _required_fields(data, ["username", "otp"])
    if missing:
        return _json_error("Missing required fields", "VALIDATION_ERROR", 400, missing=missing)

    username = str(data["username"]).strip()
    otp_in = str(data["otp"]).strip()

    if not re.fullmatch(r"\d{6}", otp_in):
        return _json_error("OTP must be a 6-digit number", "INVALID_OTP_FORMAT", 400)

    try:
        conn = get_db_connection()
        _ensure_otp_column_exists(conn)

        with conn.cursor() as cur:
            cur.execute("SELECT otp FROM users WHERE username=%s LIMIT 1", (username,))
            row = cur.fetchone()
            if not row:
                return _json_error("Username not found", "USERNAME_NOT_FOUND", 404)

            stored_otp = row.get("otp")
            if stored_otp is None:
                return _json_error("Account already verified", "ALREADY_VERIFIED", 400)

            if str(stored_otp).strip() != otp_in:
                return _json_error("Invalid OTP", "OTP_MISMATCH", 401)

            cur.execute("UPDATE users SET otp=NULL WHERE username=%s", (username,))

        return _json_ok("Account verified", username=username)

    except DBConnectionError as e:
        return _json_error("DB connection failed", "DB_CONNECTION_FAILED", 500, detail=str(e))
    except pymysql.MySQLError as e:
        return _json_error("Database error", "DB_ERROR", 500, detail=str(e))
    except Exception as e:
        return _json_error("Unexpected error", "UNEXPECTED_ERROR", 500, detail=str(e))


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    missing = _required_fields(data, ["email", "password"])
    if missing:
        return _json_error("Missing required fields", "VALIDATION_ERROR", 400, missing=missing)

    email = str(data["email"]).strip().lower()
    password = str(data["password"])

    if not _is_valid_email(email):
        return _json_error("Invalid email format", "INVALID_EMAIL", 400)

    if len(password) < 6:
        # Keep it consistent with earlier validation rules.
        return _json_error("Invalid credentials", "INVALID_CREDENTIALS", 401)

    try:
        conn = get_db_connection()
        _ensure_otp_column_exists(conn)

        with conn.cursor() as cur:
            cur.execute("""
                SELECT user_id, username, password, user_role, otp
                FROM users WHERE email=%s LIMIT 1
                """, (email,))            
            user = cur.fetchone()
            if not user:
                return _json_error("Invalid email or password", "INVALID_CREDENTIALS", 401)

            stored_hash = (user.get("password") or "").encode("utf-8")
            if not bcrypt.checkpw(password.encode("utf-8"), stored_hash):
                return _json_error("Invalid email or password", "INVALID_CREDENTIALS", 401)

            otp_value = user.get("otp")
            if otp_value is not None:
                return _json_error("Account not verified. Please verify OTP.", "OTP_NOT_VERIFIED", 403)

        session.clear()
        session["user_id"] = user["user_id"]
        session["username"] = user["username"]
        session["role"] = user["user_role"]
    

        return _json_ok("Login successful",user_id=user["user_id"], username=user["username"], role=user["user_role"])

    except DBConnectionError as e:
        return _json_error("DB connection failed", "DB_CONNECTION_FAILED", 500, detail=str(e))
    except pymysql.MySQLError as e:
        return _json_error("Database error", "DB_ERROR", 500, detail=str(e))
    except Exception as e:
        return _json_error("Unexpected error", "UNEXPECTED_ERROR", 500, detail=str(e))


@auth_bp.post("/logout")
def logout():
    try:
        session.clear()
        return _json_ok("Logout successful")
    except Exception as e:
        return _json_error("Unexpected error", "UNEXPECTED_ERROR", 500, detail=str(e))


