
import numpy as np
import joblib
from pathlib import Path

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

# Generate sample booking data
np.random.seed(42)

total_records = 2000

data = {
    "previous_no_shows": np.random.randint(0, 6, total_records),
    "previous_checkins": np.random.randint(0, 15, total_records),
    "bookings_last_30_days": np.random.randint(1, 20, total_records),
    "booking_hour": np.random.randint(6, 22, total_records),
    "days_ahead": np.random.randint(0, 8, total_records),
    "is_weekend": np.random.randint(0, 2, total_records)
}

# Create a sample no-show probability
risk_score = (
    data["previous_no_shows"] * 0.35
    - data["previous_checkins"] * 0.04
    + data["days_ahead"] * 0.08
    + data["is_weekend"] * 0.10
)

probability = 1 / (1 + np.exp(-risk_score))

# Generate labels: 1 = No-show, 0 = Attended
labels = (np.random.random(total_records) < probability).astype(int)

# Prepare features
X = np.column_stack(list(data.values()))
y = labels

# Split training and testing data
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Train the ML model
model = RandomForestClassifier(
    n_estimators=100,
    random_state=42
)

model.fit(X_train, y_train)

# Evaluate the model
predictions = model.predict(X_test)

print("Model Training Completed!")
print("Accuracy:", accuracy_score(y_test, predictions))
print(classification_report(y_test, predictions))

# Save the trained model
model_path = Path(__file__).parent / "no_show_model.pkl"
joblib.dump(model, model_path)

print("Model saved at:", model_path)
