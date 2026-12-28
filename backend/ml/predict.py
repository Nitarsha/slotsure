import joblib
import numpy as np
from pathlib import Path

# Load the trained model
MODEL_PATH = Path(__file__).parent / "no_show_model.pkl"
model = joblib.load(MODEL_PATH)


def predict_no_show(
    previous_no_shows,
    previous_checkins,
    bookings_last_30_days,
    booking_hour,
    days_ahead,
    is_weekend
):
    features = np.array([[
        previous_no_shows,
        previous_checkins,
        bookings_last_30_days,
        booking_hour,
        days_ahead,
        is_weekend
    ]])

    probability = model.predict_proba(features)[0][1]

    if probability < 0.35:
        risk = "Low"
    elif probability < 0.65:
        risk = "Medium"
    else:
        risk = "High"

    return {
        "risk": risk,
        "probability": round(float(probability) * 100, 2)
    }