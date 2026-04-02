import re
import random
import secrets
import bcrypt
import pymysql
from flask import Blueprint, request, session, jsonify
from db import get_db_connection, DBConnectionError
from utils.helpers import json_error, json_ok

auth_bp = Blueprint("auth", __name__)

def _json_ok(message, **data):
    return {"success": True, "message": message, "data": data}

def _json_error(message, code, status=400):
    return {"success": False, "message": message, "error": code}, status

def _is_valid_email(email):
    return bool(re.match(r"[^@]+@[^@]+\.[^@]+", email))


# ================= REGISTER =================
@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}

    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "").strip()
    role = str(data.get("role") or "").strip()
    if role.lower() in ["farmer", "expert"]:
        role = role.capitalize()

    if not username or not password or role not in ["Farmer", "Expert"]:
        return json_error("Invalid input", 400)

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT username FROM users WHERE username=%s", (username,))
            if cur.fetchone():
                return json_error("User already exists", 400)

            try:
                # Preferred minimal schema path.
                cur.execute(
                    "INSERT INTO users (username, password, role) VALUES (%s, %s, %s)",
                    (username, password, role),
                )
            except pymysql.MySQLError:
                # Backward-compatible path for existing richer schema.
                email = f"{username}@local.invalid"
                cur.execute(
                    "INSERT INTO users (username, email, password, user_role) VALUES (%s, %s, %s, %s)",
                    (username, email, password, role),
                )

        return json_ok("User registered successfully", 200)

    except DBConnectionError:
        return json_error("DB connection failed", 500)
    except pymysql.MySQLError as e:
        return json_error("Database error", 500, detail=str(e))


# ================= VERIFY OTP =================
@auth_bp.route("/verify-otp", methods=["POST"])
def verify_otp():
    data = request.json
    username = data.get("username")
    otp = data.get("otp")

    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT otp FROM users WHERE username=%s", (username,))
        user = cur.fetchone()

        if not user:
            return _json_error("User not found", "NOT_FOUND", 404)

        if str(user["otp"]) != str(otp):
            return _json_error("Invalid OTP", "INVALID_OTP", 401)

        cur.execute("UPDATE users SET otp=NULL WHERE username=%s", (username,))
    
    conn.commit()
    return _json_ok("OTP verified")


# ================= LOGIN =================
@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}

    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "").strip()

    if not username or not password:
        return json_error("Missing credentials", 400)

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "SELECT username, role FROM users WHERE username=%s AND password=%s",
                    (username, password),
                )
                user = cur.fetchone()
            except pymysql.MySQLError:
                cur.execute(
                    "SELECT username, user_role AS role FROM users WHERE username=%s AND password=%s",
                    (username, password),
                )
                user = cur.fetchone()

            if not user:
                return json_error("Invalid username or password", 401)

            session["username"] = user["username"]
            session["role"] = user["role"]

        return json_ok("Login successful", 200, username=user["username"], role=user["role"])

    except DBConnectionError:
        return json_error("DB connection failed", 500)
    except pymysql.MySQLError as e:
        return json_error("Database error", 500, detail=str(e))


# ================= LOGOUT =================
@auth_bp.post("/logout")
def logout():
    session.clear()
    return json_ok("Logged out successfully", 200)


# ================= FORGOT PASSWORD =================
@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json() or {}
    email = data.get("email", "").strip()

    if not email:
        return jsonify({"success": False, "message": "Email is required"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if user exists
        cursor.execute("SELECT user_id, username FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if not user:
            # Security: Don't reveal if email exists
            return _json_ok("If email exists, you will receive OTP instructions", otp="000000")

        # Generate 6-digit OTP
        otp = str(random.randint(100000, 999999))

        # Update user's OTP
        cursor.execute("UPDATE users SET otp=%s WHERE user_id=%s", (otp, user["user_id"]))
        conn.commit()

        # Return OTP for now (in production, send via email)
        return _json_ok("OTP generated", otp=otp, username=user["username"])

    except Exception as e:
        return jsonify({"success": False, "message": "DB error", "error": str(e)}), 500


# ================= RESET PASSWORD =================
@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()

    if not username or not password:
        return jsonify({"success": False, "message": "Username and password are required"}), 400

    if len(password) < 6:
        return jsonify({"success": False, "message": "Password must be at least 6 characters"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if user exists
        cursor.execute("SELECT user_id FROM users WHERE username=%s", (username,))
        user = cursor.fetchone()

        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404

        # Hash new password
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

        # Update password and clear OTP
        cursor.execute(
            "UPDATE users SET password=%s, otp=NULL WHERE username=%s",
            (hashed, username)
        )
        conn.commit()

        return _json_ok("Password reset successfully")

    except Exception as e:
        return jsonify({"success": False, "message": "DB error", "error": str(e)}), 500