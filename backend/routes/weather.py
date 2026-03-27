from __future__ import annotations

import requests
from flask import Blueprint, jsonify, request


weather_bp = Blueprint("weather", __name__)

API_KEY = "b18e9705aaddf8a77f0f9d791e6cc0cb"


@weather_bp.get("")
def get_weather():
    city = str(request.args.get("city") or "").strip()
    if not city:
        return jsonify({"success": False, "message": "city query parameter is required"}), 400

    if not API_KEY:
        return jsonify({"success": False, "message": "Weather API key missing"}), 500

    url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric"

    try:
        resp = requests.get(url, timeout=12)
    except requests.RequestException:
        return jsonify({"success": False, "message": "Weather service unavailable"}), 503

    if resp.status_code != 200:
        return jsonify({"success": False, "message": "Failed to fetch weather data"}), 502

    try:
        payload = resp.json()
        main = payload.get("main", {}) or {}
        weather_arr = payload.get("weather", []) or []
        condition = "Unknown"
        if weather_arr and isinstance(weather_arr[0], dict):
            condition = str(weather_arr[0].get("description") or "Unknown").title()

        data = {
            "temperature": main.get("temp"),
            "humidity": main.get("humidity"),
            "condition": condition,
        }
        return jsonify({"success": True, "data": data}), 200
    except Exception:
        return jsonify({"success": False, "message": "Invalid response from weather service"}), 502

