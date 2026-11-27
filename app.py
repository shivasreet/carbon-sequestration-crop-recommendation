
from flask import Flask, render_template, request
import pandas as pd

from recommendation import get_suitable_crops
from optimizer import optimize_land
from carbon_credit import carbon_credit_summary

from soil_api import soil_api
from weather_api import weather_api, get_weather_data
from weather_filter import filter_by_weather

import joblib
from ml_predict import predict_crop

app = Flask(__name__)

# Register API blueprints
app.register_blueprint(soil_api)
app.register_blueprint(weather_api)


# ==========================================
# LOAD DATASET
# ==========================================

crop_data = pd.read_excel(
    "datasets/crop_dataset_v2.xlsx"
)


# ==========================================
# LOAD MACHINE LEARNING MODEL
# ==========================================

model = joblib.load("model.pkl")
encoders = joblib.load("encoders.pkl")
target_encoder = joblib.load("target_encoder.pkl")


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():
    return render_template("index.html")


# ==========================================
# INPUT PAGE
# ==========================================

@app.route("/input")
def input_page():
    return render_template("input.html")


# ==========================================
# ECO-IMPACT SCORE
# ==========================================

def calculate_eco_impact(
    offset_percentage,
    soil,
    water,
    crops
):
    """
    Calculate a project-defined Eco-Impact Score
    out of 100.

    This is a rule-based score, not an ML prediction.
    """

    # Carbon offset contribution: 40 points
    carbon_score = min(
        max(offset_percentage, 0),
        100
    ) * 0.40

    # Soil suitability: 20 points
    # Crops have already passed the soil filtering stage.
    soil_score = 20 if not crops.empty else 0

    # Water suitability: 20 points
    # Crops have already passed the water filtering stage.
    water_score = 20 if not crops.empty else 0

    # Crop diversity: 20 points
    crop_count = crops["Crop_Name"].nunique()

    diversity_score = min(
        crop_count / 3,
        1
    ) * 20

    total_score = (
        carbon_score
        + soil_score
        + water_score
        + diversity_score
    )

    return round(total_score, 2)


# ==========================================
# RESULT PAGE
# ==========================================

@app.route("/result", methods=["POST"])
def result():

    district = request.form["district"]
    industry = request.form["industry"]

    co2 = float(request.form["co2"])
    land = float(request.form["land"])

    soil = request.form["soil"]
    water = request.form["water"]

    # ======================================
    # MACHINE LEARNING PREDICTION
    # ======================================

    predicted_crop = predict_crop(
        model,
        encoders,
        target_encoder,
        soil,
        water
    )

    print("Predicted Crop:", predicted_crop)

    # ======================================
    # RULE-BASED CROP RECOMMENDATION
    # ======================================

    crops = get_suitable_crops(
        crop_data,
        district,
        industry,
        soil,
        water
    )

    # ======================================
    # WEATHER-BASED FILTERING
    # ======================================

    weather = get_weather_data(district)

    crops = filter_by_weather(
        crops,
        weather
    )

    # ======================================
    # LAND OPTIMIZATION
    # ======================================

    recommended = optimize_land(
        crops,
        land,
        co2
    )

    # ======================================
    # ANNUAL CARBON CAPTURE
    # ======================================

    total_captured = round(
        recommended["Carbon_Captured"].sum(),
        2
    )

    # ======================================
    # CARBON OFFSET DASHBOARD
    # ======================================

    if co2 > 0:
        offset_percentage = round(
            (total_captured / co2) * 100,
            2
        )
    else:
        offset_percentage = 0

    remaining_emissions = round(
        max(co2 - total_captured, 0),
        2
    )

    additional_capture = round(
        max(total_captured - co2, 0),
        2
    )

    # ======================================
    # CARBON CAPTURE TIMELINE
    # ======================================

    carbon_timeline = {
        "1_year": round(total_captured * 1, 2),
        "3_years": round(total_captured * 3, 2),
        "5_years": round(total_captured * 5, 2),
        "10_years": round(total_captured * 10, 2)
    }

    # ======================================
    # CARBON CREDITS
    # ======================================

    credit_info = carbon_credit_summary(
        total_captured
    )

    # ======================================
    # ECO-IMPACT SCORE
    # ======================================

    eco_impact_score = calculate_eco_impact(
        offset_percentage,
        soil,
        water,
        recommended
    )

    # ======================================
    # SEND DATA TO RESULT PAGE
    # ======================================

    return render_template(
        "result.html",

        district=district,
        industry=industry,
        co2=co2,
        land=land,
        soil=soil,
        water=water,

        crops=recommended.to_dict(
            orient="records"
        ),

        total_captured=total_captured,
        offset_percentage=offset_percentage,
        remaining_emissions=remaining_emissions,
        additional_capture=additional_capture,

        carbon_timeline=carbon_timeline,

        carbon_credits=credit_info["Carbon_Credits"],
        credit_value=credit_info["Credit_Value_INR"],

        eco_impact_score=eco_impact_score
    )


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)
