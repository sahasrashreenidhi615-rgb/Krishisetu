from __future__ import annotations

import pymysql
from flask import Blueprint, jsonify, session

from db import DBConnectionError, get_db_connection
from utils.helpers import json_error, login_required, role_required


fertilizer_bp = Blueprint("fertilizer", __name__)


def farmer_required(fn):
    return role_required("Farmer")(login_required(fn))


@fertilizer_bp.get("/recommend")
@farmer_required
def recommend_fertilizer():
    username = session.get("username")
    if not username:
        return json_error("Authentication required", 401)

    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT farmer_id FROM farmers WHERE username=%s LIMIT 1", (username,))
            farmer = cur.fetchone()
            if not farmer:
                return jsonify({"success": False, "message": "Please create farmer profile first"}), 400

            farmer_id = farmer.get("farmer_id")
            cur.execute("SELECT * FROM soil_data WHERE farmer_id=%s LIMIT 1", (farmer_id,))
            soil = cur.fetchone()

        if not soil:
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "Soil data not found. Please add soil data first",
                    }
                ),
                400,
            )

        # Rule-based recommendation (NO ML)
        recommendations: list[str] = []

        try:
            nitrogen = float(soil.get("nitrogen"))
            phosphorus = float(soil.get("phosphorus"))
            potassium = float(soil.get("potassium"))
            organic_carbon = float(soil.get("organic_carbon"))
        except Exception:
            return jsonify({"success": False, "message": "Invalid soil data values"}), 500

        if nitrogen < 50:
            recommendations.append("Urea")
        if phosphorus < 30:
            recommendations.append("DAP")
        if potassium < 30:
            recommendations.append("MOP")
        if organic_carbon < 0.5:
            recommendations.append("Compost / Organic fertilizer")

        if recommendations:
            return (
                jsonify(
                    {
                        "success": True,
                        "message": "Fertilizer recommendations generated",
                        "recommendations": recommendations,
                    }
                ),
                200,
            )

        return (
            jsonify(
                {
                    "success": True,
                    "message": "Soil is healthy. No additional fertilizer needed",
                    "recommendations": [],
                }
            ),
            200,
        )

    except DBConnectionError:
        return jsonify({"success": False, "message": "DB connection failed"}), 500
    except pymysql.MySQLError:
        return jsonify({"success": False, "message": "Database operation failed"}), 500
    except Exception:
        return jsonify({"success": False, "message": "Unexpected error"}), 500

