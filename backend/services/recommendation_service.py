import numpy as np

from routes.ai import _FEATURES, load_or_train_model
from routes.fertilizer import get_fertilizer_recommendation
from services.seed_service import get_seed_recommendation


def full_recommendation(data):
    try:
        mode = data.get("mode")
        location = data.get("location")
        crop = data.get("crop")

        fertilizer = None
        seeds = None

        if mode == "existing":
            crop = crop or "rice"
            fertilizer = get_fertilizer_recommendation(crop)

            return {
                "success": True,
                "crop": crop,
                "fertilizer": str(fertilizer),
                "location": location,
                "mode": mode
            }

        elif mode == "new":
            try:
                from routes.ai import _FEATURES, load_or_train_model
                import numpy as np

                model = load_or_train_model()

                values = []
                for f in _FEATURES:
                    values.append(float(data.get(f, 0)))

                prediction = model.predict([values])[0]
                crop = str(prediction)

            except Exception as e:
                print("ML FAILED:", e)
                crop = crop or "rice"

            fertilizer = get_fertilizer_recommendation(crop)

            try:
                seeds = get_seed_recommendation(crop)
            except Exception:
                seeds = []

            return {
                "success": True,
                "crop": crop,
                "fertilizer": str(fertilizer),
                "seeds": seeds,
                "location": location,
                "mode": mode
            }

        return {
            "success": False,
            "message": "Invalid mode"
        }

    except Exception as e:
        print("FULL ERROR:", e)
        return {
            "success": False,
            "message": "Server error"
        }