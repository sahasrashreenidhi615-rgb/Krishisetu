from __future__ import annotations

from flask import Blueprint, request, session

from db import DBConnectionError, get_db_connection
from utils.helpers import json_error, json_ok, login_required, role_required


soil_bp = Blueprint("soil", __name__)


def farmer_required(fn):
    # Ensures role == "Farmer"
    return role_required("Farmer")(login_required(fn))


_FIELDS = ["soil_ph", "nitrogen", "phosphorus", "potassium", "organic_carbon"]


def _json_error_with_error_field(message: str, error: str, status_code: int = 400):
    return {"success": False, "message": message, "error": error}, status_code


def _parse_numeric_fields(payload: dict):
    missing = [k for k in _FIELDS if k not in payload or payload.get(k) is None]
    if missing:
        return None, None, {"message": "Missing required fields", "missing": missing}, 400

    values = {}
    invalid = []
    for k in _FIELDS:
        try:
            values[k] = float(payload.get(k))
        except Exception:
            invalid.append(k)

    if invalid:
        return None, None, {"message": "All fields must be numeric", "invalid": invalid}, 400

    return values, None, None, 200


def _get_farmer_id():
    username = session.get("username")
    if not username:
        return None
    return username


@soil_bp.post("/data")
@farmer_required
def upsert_soil_data():
    payload = request.get_json(silent=True) or {}

    values, _, err, code = _parse_numeric_fields(payload)
    if err:
        return _json_error_with_error_field(err["message"], "VALIDATION_ERROR", code)

    username = _get_farmer_id()
    if not username:
        return _json_error_with_error_field("Authentication required", "AUTH_REQUIRED", 401)

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT farmer_id FROM farmers WHERE username=%s LIMIT 1", (username,))
            farmer = cur.fetchone()
            if not farmer:
                return _json_error_with_error_field(
                    "Please create farmer profile first",
                    "FARMER_PROFILE_NOT_FOUND",
                    400,
                )

            farmer_id = farmer.get("farmer_id")

            cur.execute("SELECT 1 FROM soil_data WHERE farmer_id=%s LIMIT 1", (farmer_id,))
            exists = cur.fetchone() is not None

            if exists:
                cur.execute(
                    """
                    UPDATE soil_data
                    SET soil_ph=%s, nitrogen=%s, phosphorus=%s, potassium=%s, organic_carbon=%s
                    WHERE farmer_id=%s
                    """,
                    (
                        values["soil_ph"],
                        values["nitrogen"],
                        values["phosphorus"],
                        values["potassium"],
                        values["organic_carbon"],
                        farmer_id,
                    ),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO soil_data (farmer_id, soil_ph, nitrogen, phosphorus, potassium, organic_carbon)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        farmer_id,
                        values["soil_ph"],
                        values["nitrogen"],
                        values["phosphorus"],
                        values["potassium"],
                        values["organic_carbon"],
                    ),
                )

        conn.commit()
        return json_ok("Soil data saved", 200)

    except DBConnectionError as e:
        return _json_error_with_error_field("DB connection failed", str(e), 500)
    except Exception as e:
        # Avoid leaking SQL; keep stable error surface
        return _json_error_with_error_field("Database operation failed", "DB_ERROR", 500)


@soil_bp.get("/data")
@farmer_required
def get_soil_data():
    username = _get_farmer_id()
    if not username:
        return _json_error_with_error_field("Authentication required", "AUTH_REQUIRED", 401)

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT farmer_id FROM farmers WHERE username=%s LIMIT 1", (username,))
            farmer = cur.fetchone()
            if not farmer:
                return _json_error_with_error_field(
                    "Please create farmer profile first",
                    "FARMER_PROFILE_NOT_FOUND",
                    400,
                )

            farmer_id = farmer.get("farmer_id")

            cur.execute(
                """
                SELECT farmer_id, soil_ph, nitrogen, phosphorus, potassium, organic_carbon
                FROM soil_data
                WHERE farmer_id=%s
                """,
                (farmer_id,),
            )
            row = cur.fetchone()
            if not row:
                # If there's no soil row yet, return empty object (or 404).
                return _json_error_with_error_field("Soil data not found", "SOIL_DATA_NOT_FOUND", 404)

        return json_ok("Soil data fetched", 200, data=row)

    except DBConnectionError as e:
        return _json_error_with_error_field("DB connection failed", str(e), 500)
    except Exception:
        return _json_error_with_error_field("Database operation failed", "DB_ERROR", 500)

