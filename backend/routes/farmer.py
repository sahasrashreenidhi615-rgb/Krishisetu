import pymysql
from flask import Blueprint, request, session

from db import DBConnectionError, get_db_connection
from utils.helpers import is_valid_mobile, json_error, json_ok, login_required, role_required


farmer_bp = Blueprint("farmer", __name__)


def _required_fields_present(data: dict, required: list[str]) -> list[str]:
    missing: list[str] = []
    for k in required:
        if k not in data or data.get(k) is None:
            missing.append(k)
            continue
        if isinstance(data.get(k), str) and not str(data.get(k)).strip():
            missing.append(k)
    return missing


def _ensure_farmers_table(conn):
    """
    Best-effort schema setup to support one-to-one farmer profiles by `username`.
    """
    with conn.cursor() as cur:
        # Ensure username can be referenced (unique index required for FK)
        try:
            cur.execute("ALTER TABLE users ADD UNIQUE KEY uq_users_username (username)")
        except Exception:
            pass

        # Create farmers table (prefer FK; fallback to no-FK for environments where FK cannot be created)
        try:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS farmers (
                  username VARCHAR(100) NOT NULL,
                  mobile_number VARCHAR(20) NOT NULL,
                  crop_type VARCHAR(100) NOT NULL,
                  location VARCHAR(255) NOT NULL,
                  land_size DECIMAL(10,2) NOT NULL,
                  irrigation_type VARCHAR(100) NOT NULL,
                  survey_number VARCHAR(100) NOT NULL,
                  soil_report_file TEXT NOT NULL,
                  PRIMARY KEY (username),
                  CONSTRAINT fk_farmers_username
                    FOREIGN KEY (username) REFERENCES users(username)
                    ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
        except pymysql.MySQLError:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS farmers (
                  username VARCHAR(100) NOT NULL,
                  mobile_number VARCHAR(20) NOT NULL,
                  crop_type VARCHAR(100) NOT NULL,
                  location VARCHAR(255) NOT NULL,
                  land_size DECIMAL(10,2) NOT NULL,
                  irrigation_type VARCHAR(100) NOT NULL,
                  survey_number VARCHAR(100) NOT NULL,
                  soil_report_file TEXT NOT NULL,
                  PRIMARY KEY (username)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )


def _get_username_or_fail():
    username = session.get("username")
    if not username:
        return None
    return str(username)


# Decorator: logged-in user required (SRS)
def farmer_required(fn):
    # Ensures role == "Farmer" (SRS)
    return role_required("Farmer")(fn)


# GET /farmer/test (legacy from Module 0 requirement)
@farmer_bp.get("/test")
@farmer_required
def farmer_test():
    return json_ok(
        "Farmer route working",
        200,
        username=session.get("username"),
    )


@farmer_bp.post("/profile")
@farmer_required
def upsert_profile():
    data = request.get_json(silent=True) or {}
    required = [
        "mobile_number",
        "crop_type",
        "location",
        "land_size",
        "irrigation_type",
    ]
    missing = _required_fields_present(data, required)
    if missing:
        return json_error("Missing required fields", 400, missing=missing)

    username = _get_username_or_fail()
    if not username:
        return json_error("Authentication required", 401)

    mobile_number = str(data["mobile_number"]).strip()
    if not is_valid_mobile(mobile_number):
        return json_error("Invalid mobile number. Use 10-15 digits.", 400)

    crop_type = str(data["crop_type"]).strip()
    location = str(data["location"]).strip()
    irrigation_type = str(data["irrigation_type"]).strip()
    # Optional fields (SRS). Stored as empty strings if not provided.
    survey_number = str(data.get("survey_number") or "").strip()
    soil_report_file = str(data.get("soil_report_file") or "").strip()

    try:
        land_size = float(data["land_size"])
    except Exception:
        return json_error("land_size must be a number", 400)

    try:
        conn = get_db_connection()
        _ensure_farmers_table(conn)
        with conn.cursor() as cur:
            # Check if profile exists
            cur.execute("SELECT * FROM farmers WHERE username=%s", (username,))
            exists = cur.fetchone() is not None

            if exists:
                cur.execute(
                    """
                    UPDATE farmers
                    SET mobile_number=%s,
                        crop_type=%s,
                        location=%s,
                        land_size=%s,
                        irrigation_type=%s,
                        survey_number=%s,
                        soil_report_file=%s
                    WHERE username=%s
                    """,
                    (
                        mobile_number,
                        crop_type,
                        location,
                        land_size,
                        irrigation_type,
                        survey_number,
                        soil_report_file,
                        username,
                    ),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO farmers
                      (username, mobile_number, crop_type, location, land_size, irrigation_type, survey_number, soil_report_file)
                    VALUES
                      (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        username,
                        mobile_number,
                        crop_type,
                        location,
                        land_size,
                        irrigation_type,
                        survey_number,
                        soil_report_file,
                    ),
                )

        conn.commit()
        return json_ok("Profile saved", 200)

    except DBConnectionError as e:
        return json_error("DB connection failed", 500)
    except pymysql.MySQLError as e:
        return json_error("Database operation failed", 500)
    except Exception as e:
        return json_error("Unexpected error", 500)


@farmer_bp.get("/profile")
@farmer_required
def get_profile():
    try:
        username = _get_username_or_fail()
        if not username:
            return json_error("Authentication required", 401)

        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT username, mobile_number, crop_type, location, land_size, irrigation_type, survey_number, soil_report_file
                FROM farmers
                WHERE username=%s
                """,
                (username,),
            )
            profile = cur.fetchone()
            if not profile:
                return json_error("Profile not found", 404)
        return json_ok("Profile fetched", 200, profile=profile)

    except DBConnectionError as e:
        return json_error("DB connection failed", 500)
    except pymysql.MySQLError as e:
        return json_error("Database operation failed", 500)
    except Exception as e:
        return json_error("Unexpected error", 500)


@farmer_bp.put("/profile")
@farmer_required
def update_profile():
    # Reuse upsert logic (keeps one-to-one consistency)
    return upsert_profile()

