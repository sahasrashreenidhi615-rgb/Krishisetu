from __future__ import annotations

import json

import pymysql
from flask import Blueprint, jsonify, request, session

from db import DBConnectionError, get_db_connection
from routes.ai import _FEATURES
from services.recommendation_service import full_recommendation

recommendation_bp = Blueprint("recommendation", __name__)


def _to_text(value):
    if value is None:
        return None
    if isinstance(value, (list, dict)):
        return json.dumps(value)
    return str(value)


@recommendation_bp.post("/full")
def full_recommendation_route():
    user_id = 1

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = {}

    raw_mode = payload.get("mode")
    if raw_mode is None or (isinstance(raw_mode, str) and not raw_mode.strip()):
        return jsonify({"success": False, "message": "mode is required"}), 400

    mode = str(raw_mode).strip().lower()
    if mode == "new":
        missing = [f for f in _FEATURES if f not in payload]
        if missing:
            print("Missing ML fields:", missing)

    data = {**payload, "user_id": user_id, "mode": mode}

    try:
        result = full_recommendation(data)
    except (TypeError, ValueError) as e:
        return jsonify({"success": False, "message": "Invalid input", "detail": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "message": "Recommendation failed", "detail": str(e)}), 500

    crop = result.get("crop")
    crop_str = crop if crop is None else str(crop)[:50]
    loc = result.get("location")
    loc_str = loc if loc is None else str(loc)[:100]
    mode_str = result.get("mode")
    mode_out = mode_str if mode_str is None else str(mode_str)[:20]

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO recommendations (user_id, crop, seeds, fertilizer, location, mode)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    crop_str,
                    _to_text(result.get("seeds")),
                    _to_text(result.get("fertilizer")),
                    loc_str,
                    mode_out,
                ),
            )
    except DBConnectionError:
        return jsonify({"success": False, "message": "DB connection failed"}), 500
    except pymysql.MySQLError:
        return jsonify({"success": False, "message": "Failed to save recommendation"}), 500

    # Return a flat response so frontend can render cleanly.
    return jsonify(result), 200
