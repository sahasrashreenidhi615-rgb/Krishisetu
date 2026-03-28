import re
import random
import secrets
import bcrypt
import pymysql
from flask import Blueprint, current_app, request, session, jsonify
from db import get_db_connection

auth_bp = Blueprint("auth", __name__)

def _json_ok(message, **data):
    return {"success": True, "message": message, "data": data}

def _json_error(message, code, status=400):
    return {"success": False, "message": message, "error": code}, status

def _is_valid_email(email):
    return bool(re.match(r"[^@]+@[^@]+\.[^@]+", email))


# ================= REGISTER =================
@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.json

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    role = data.get("role") or data.get("user_role")

    if not all([username, email, password, role]):
        return _json_error("Missing fields", "VALIDATION")

    role = role.lower()
    role = "Farmer" if role == "farmer" else "Expert"

    otp = str(secrets.randbelow(999999)).zfill(6)
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        if cur.fetchone():
            return _json_error("Email exists", "DUPLICATE")

        cur.execute("""
            INSERT INTO users (username, email, password, otp, user_role)
            VALUES (%s, %s, %s, %s, %s)
        """, (username, email, hashed, otp, role))
    
    conn.commit()
    return _json_ok("OTP generated", otp=otp)   # TEMP: show OTP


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
@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.json
    email = data.get("email")
    password = data.get("password")

    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()

        if not user:
            return _json_error("Invalid credentials", "INVALID", 401)

        if not bcrypt.checkpw(password.encode(), user["password"].encode()):
            return _json_error("Invalid credentials", "INVALID", 401)

        if user["otp"] is not None:
            return _json_error("Verify OTP first", "OTP_REQUIRED", 403)

    session["user_id"] = user["user_id"]
    session["username"] = user["username"]
    session["role"] = user["user_role"]

    return _json_ok("Login success", username=user["username"], role=user["user_role"])


# ================= LOGOUT =================
@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return _json_ok("Logout success")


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