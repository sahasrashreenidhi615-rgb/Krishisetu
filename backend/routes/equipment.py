from flask import Blueprint
from db import get_db_connection

equipment_bp = Blueprint("equipment", __name__)


@equipment_bp.route("/list", methods=["GET"])
def get_equipment():
    try:
        conn = get_db_connection()

        with conn.cursor() as cur:
            cur.execute("""
                SELECT name, type, description, price, availability,
                image_url, youtube_link, purchase_link
                FROM equipment
                """)            
            data = cur.fetchall()

        return {
            "success": True,
            "data": data
        }

    except Exception as e:
        return {
            "success": False,
            "message": "Failed to fetch equipment",
            "error": str(e)
        }, 500