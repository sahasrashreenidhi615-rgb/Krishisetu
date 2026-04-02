from __future__ import annotations

import pymysql
from flask import Blueprint, jsonify, session

from db import DBConnectionError, get_db_connection
from utils.helpers import login_required, role_required


fertilizer_bp = Blueprint("fertilizer", __name__)


def farmer_required(fn):
    return role_required("Farmer")(login_required(fn))


def get_fertilizer_recommendation(crop):
    data = {
        "rice": "Urea",
        "wheat": "DAP",
        "cotton": "NPK",
        "maize": "NPK 20-20-0"
    }

    if not crop:
        return "General Fertilizer"

    return data.get(crop.lower(), "General Fertilizer")


@fertilizer_bp.get("/recommend")
@farmer_required
def recommend_fertilizer():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT username FROM users WHERE user_id=%s LIMIT 1", (session["user_id"],))
            user_row = cur.fetchone() or {}
            username = user_row.get("username")

            crop = None
            if username:
                cur.execute("SELECT crop_type FROM farmers WHERE username=%s LIMIT 1", (username,))
                farmer_row = cur.fetchone() or {}
                crop = farmer_row.get("crop_type")

        fert = get_fertilizer_recommendation(crop)
        return jsonify({"success": True, "recommendations": [str(fert)]}), 200
    except DBConnectionError:
        return jsonify({"success": False, "message": "DB connection failed"}), 500
    except pymysql.MySQLError:
        return jsonify({"success": False, "message": "Database operation failed"}), 500
    except Exception:
        return jsonify({"success": False, "message": "Unexpected error"}), 500
