from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from flask import Blueprint, jsonify, request, session
from sklearn.ensemble import RandomForestClassifier

from utils.helpers import json_error


ai_bp = Blueprint("ai", __name__)


_FEATURES = [
    "nitrogen",
    "phosphorus",
    "potassium",
    "temperature",
    "humidity",
    "ph",
    "rainfall",
]


def _model_path() -> Path:
    # backend/models/crop_recommendation_model.pkl
    return Path(__file__).resolve().parents[1] / "models" / "crop_recommendation_model.pkl"


def _ensure_model_dir():
    p = _model_path().parent
    p.mkdir(parents=True, exist_ok=True)


def _train_fallback_model() -> RandomForestClassifier:
    """
    Fallback training data for demo purposes.
    If you add a real dataset later, replace this with loading CSV and training properly.
    """
    # Simple synthetic-ish samples around typical ranges.
    samples = [
        # rice (warm + high humidity + high rainfall)
        ([90, 40, 40, 27, 85, 6.5, 220], "rice"),
        ([80, 35, 35, 26, 88, 6.7, 200], "rice"),
        ([95, 45, 45, 28, 82, 6.4, 240], "rice"),
        # wheat (cooler + moderate rainfall)
        ([120, 50, 50, 18, 55, 6.8, 80], "wheat"),
        ([110, 45, 55, 20, 50, 7.0, 70], "wheat"),
        ([130, 55, 60, 17, 52, 6.9, 90], "wheat"),
        # maize (moderate temp + moderate humidity + moderate rainfall)
        ([100, 40, 60, 24, 65, 6.5, 120], "maize"),
        ([90, 35, 55, 25, 60, 6.6, 110], "maize"),
        ([105, 42, 65, 23, 68, 6.4, 130], "maize"),
        # cotton (warm + lower rainfall)
        ([60, 30, 40, 30, 50, 7.5, 60], "cotton"),
        ([65, 28, 38, 31, 48, 7.6, 55], "cotton"),
        ([55, 32, 42, 29, 52, 7.4, 65], "cotton"),
        # sugarcane (warm + high rainfall)
        ([140, 60, 80, 29, 75, 6.2, 180], "sugarcane"),
        ([135, 58, 78, 28, 78, 6.3, 190], "sugarcane"),
        ([145, 62, 82, 30, 72, 6.1, 170], "sugarcane"),
    ]

    X = np.array([s[0] for s in samples], dtype=float)
    y = np.array([s[1] for s in samples], dtype=str)

    model = RandomForestClassifier(
        n_estimators=200,
        random_state=42,
    )
    model.fit(X, y)
    return model


def load_or_train_model():
    """
    Loads a pre-trained model if present, otherwise trains a simple model and saves it.
    """
    path = _model_path()
    try:
        if path.exists():
            return joblib.load(path)
    except Exception:
        # If load fails, fall back to retraining.
        pass

    _ensure_model_dir()
    model = _train_fallback_model()
    try:
        joblib.dump(model, path)
    except Exception:
        # Saving is optional; ignore failure.
        pass
    return model


def _parse_numeric_fields(payload: dict):
    missing = [k for k in _FEATURES if k not in payload]
    if missing:
        return None, {"message": "Missing required fields", "missing": missing}, 400

    values = []
    invalid = []
    for k in _FEATURES:
        v = payload.get(k)
        try:
            values.append(float(v))
        except Exception:
            invalid.append(k)

    if invalid:
        return None, {"message": "All fields must be numeric", "invalid": invalid}, 400

    return np.array(values, dtype=float).reshape(1, -1), None, None


@ai_bp.post("/crop-recommendation")
def crop_recommendation():
    try:
        data = request.json or {}
        
        # Get username from session
        username = session.get("username")
        if not username:
            return json_error("Authentication required", 401)

        from db import get_db_connection

        conn = get_db_connection()
        with conn.cursor() as cur:
            # Try to fetch soil data from farmer profile
            cur.execute("SELECT farmer_id FROM farmers WHERE username=%s LIMIT 1", (username,))
            farmer = cur.fetchone()
            
            soil_row = None
            if farmer:
                farmer_id = farmer.get("farmer_id")
                cur.execute("SELECT * FROM soil_data WHERE farmer_id=%s LIMIT 1", (farmer_id,))
                soil_row = cur.fetchone()

        # Use provided form inputs OR soil_row data with fallback defaults
        nitrogen = data.get("nitrogen") or (soil_row.get("nitrogen") if soil_row else 90)
        phosphorus = data.get("phosphorus") or (soil_row.get("phosphorus") if soil_row else 40)
        potassium = data.get("potassium") or (soil_row.get("potassium") if soil_row else 40)
        soil_ph = data.get("ph") or (soil_row.get("soil_ph") if soil_row else 6.5)
        temperature = data.get("temperature") or 25.0
        humidity = data.get("humidity") or 60.0
        rainfall = data.get("rainfall") or 100.0

        # Prepare model input
        X = np.array(
            [[
                float(nitrogen),
                float(phosphorus),
                float(potassium),
                float(temperature),
                float(humidity),
                float(soil_ph),
                float(rainfall)
            ]],
            dtype=float,
        )

        # Predict
        model = load_or_train_model()
        pred = model.predict(X)[0]

        return jsonify({"success": True, "data": {"crop": str(pred)}}), 200

    except Exception as e:
        return json_error("Crop recommendation failed", 500, error=str(e))

