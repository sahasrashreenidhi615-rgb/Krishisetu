from __future__ import annotations

import threading
from pathlib import Path

from flask import Blueprint, jsonify, request, session

from tensorflow.keras.models import load_model
import numpy as np
from PIL import Image

from utils.helpers import json_error, login_required
from db import get_db_connection


disease_bp = Blueprint("disease", __name__)

MODEL_PATH = "models/disease_model.h5"
model = None
_MODEL_LOCK = threading.Lock()
_MODEL_INPUT_SHAPE_LOGGED = False


def get_model():
    global model
    if model is not None:
        return model

    with _MODEL_LOCK:
        if model is not None:
            return model

        resolved = (Path(__file__).resolve().parents[1] / MODEL_PATH).resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"Model file not found at: {resolved}")

        model = load_model(str(resolved))

        global _MODEL_INPUT_SHAPE_LOGGED
        input_shape = getattr(model, "input_shape", None)
        if not _MODEL_INPUT_SHAPE_LOGGED:
            print("Model expects input shape:", input_shape)
            _MODEL_INPUT_SHAPE_LOGGED = True

        return model


def preprocess_image(file):
    img = Image.open(file).convert("RGB")

    fallback_w, fallback_h = 224, 224
    img_width, img_height = fallback_w, fallback_h

    try:
        input_shape = get_model().input_shape

        if input_shape and isinstance(input_shape, (tuple, list)) and len(input_shape) >= 3:
            maybe_h = input_shape[1]
            maybe_w = input_shape[2]
            if isinstance(maybe_h, int) and isinstance(maybe_w, int):
                img_height, img_width = maybe_h, maybe_w
    except Exception:
        img_width, img_height = fallback_w, fallback_h

    img = img.resize((img_width, img_height))
    arr = np.array(img) / 255.0
    arr = np.expand_dims(arr, axis=0)
    return arr


LABELS = [
    "Leaf Blight",
    "Powdery Mildew",
    "Rust",
    "Healthy",
]


@disease_bp.post("/predict")
@login_required
def predict_disease():
    # Check image
    if "image" not in request.files:
        return json_error("Image is required", 400)

    file = request.files["image"]
    if not file or not getattr(file, "filename", ""):
        return json_error("Image is required", 400)

    # Preprocess
    try:
        img = preprocess_image(file)
    except Exception:
        return jsonify({"success": False, "message": "Invalid image file"}), 400

    # Load model
    try:
        m = get_model()
    except FileNotFoundError as e:
        return jsonify({"success": False, "message": "Model not found", "error": str(e)}), 500
    except Exception as e:
        return jsonify({"success": False, "message": "Model loading failed", "error": str(e)}), 500

    # Predict
    try:
        preds = m.predict(img)
        idx = int(np.argmax(preds))
        confidence = float(np.max(preds))
        disease = LABELS[idx] if idx < len(LABELS) else "Unknown"

        # ===============================
        # ✅ SAVE ALERT TO DB
        # ===============================
        try:
            conn = get_db_connection()

            with conn.cursor() as cur:
                cur.execute(
                    "SELECT farmer_id FROM farmers WHERE username=%s",
                    (session["username"],)
                )
                farmer = cur.fetchone()

                if farmer:
                    farmer_id = farmer["farmer_id"]

                    cur.execute("""
                        INSERT INTO disease_alerts (farmer_id, disease_name, alert_date)
                        VALUES (%s, %s, NOW())
                    """, (farmer_id, disease))
            
            conn.commit()
        except Exception as e:
            print("Alert insert failed:", e)
        # ================================

        return jsonify({
            "success": True,
            "disease": disease,
            "confidence": round(confidence, 2),
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "message": "Prediction failed",
            "error": str(e)
        }), 500