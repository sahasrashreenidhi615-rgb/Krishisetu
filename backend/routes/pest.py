from __future__ import annotations

from flask import Blueprint, jsonify, request, session

from utils.helpers import json_error, login_required


pest_bp = Blueprint("pest", __name__)


def _norm_text(v: str) -> str:
    return str(v or "").strip().lower()


@pest_bp.post("/recommend")
@login_required
def recommend_pest():
    data = request.get_json(silent=True) or {}

    crop = data.get("crop")
    symptom = data.get("symptom")

    missing = [k for k in ("crop", "symptom") if not data.get(k)]
    if missing:
        return json_error("Missing required fields", 400, missing=missing)

    crop_n = _norm_text(crop)
    symptom_n = _norm_text(symptom)

    # Rule-based recommendations (no ML).
    # These rules are matched by normalized exact text.
    rules = [
        # Rice
        ("rice", "yellow leaves", "Leaf Folder", "Use neem oil spray"),
        ("rice", "brown spots", "Brown Spot Disease", "Use fungicide spray"),
        ("rice", "yellowing", "Leaf Blight", "Improve drainage and apply appropriate fungicide"),
        ("rice", "white powder", "Powdery Mildew", "Use sulfur-based fungicide"),
        # Wheat
        ("wheat", "white powder", "Powdery Mildew", "Use sulfur fungicide"),
        ("wheat", "rust", "Wheat Rust", "Apply rust-resistant treatment and fungicide"),
        # Maize
        ("maize", "wilting", "Maize Stem Borer", "Install pheromone traps and apply approved insecticide"),
        ("maize", "yellow streaks", "Maize Leaf Blight", "Use leaf blight control fungicide"),
        # Cotton
        ("cotton", "leaf curl", "Cotton Leaf Curl Virus", "Remove infected plants and control whiteflies"),
        ("cotton", "chewing insects", "Chewing Insects", "Use neem-based insect repellent or approved insecticide"),
    ]

    for rule_crop, rule_symptom, pest, solution in rules:
        if crop_n == rule_crop and symptom_n == rule_symptom:
            return jsonify({"success": True, "pest": pest, "solution": solution}), 200

    # Default case
    return jsonify({"success": True, "message": "No known pest found"}), 200

