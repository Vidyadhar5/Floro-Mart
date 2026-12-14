from datetime import datetime
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from db import get_db


OCCASION_PRESETS = {
    "regular": {
        "label": "Regular Market Week",
        "festival_flag": 0,
        "wedding_season": 0,
        "multiplier_note": "Standard daily pooja & household demand",
    },
    "wedding": {
        "label": "Wedding Muhurtham Season",
        "festival_flag": 0,
        "wedding_season": 1,
        "multiplier_note": "High demand for Rose, Marigold, Jasmine garlands & Gerbera mandaps",
    },
    "diwali": {
        "label": "Diwali / Navratri Festival",
        "festival_flag": 1,
        "wedding_season": 1,
        "multiplier_note": "Peak festive surge for Marigold, Lotus, Chrysanthemum & Rose",
    },
    "ugadi": {
        "label": "Ugadi / Temple Festival",
        "festival_flag": 1,
        "wedding_season": 0,
        "multiplier_note": "Strong demand for Jasmine (Mallige), Kanakambara & Crossandra",
    },
    "valentine": {
        "label": "February Wedding & Floral Week",
        "festival_flag": 1,
        "wedding_season": 1,
        "multiplier_note": "Sharp spike in Red Dutch Rose, Lily & Gerbera bouquets",
    },
}


def predict_flower_demand(month: int = None, occasion: str = "wedding"):
    db = get_db()
    records = list(db.historical_sales.find({}))
    categories = [c["name"] for c in db.categories.find({"active": True}).sort("name", 1)]

    if not records or not categories:
        return {"occasion": occasion, "month": month or datetime.now().month, "predictions": []}

    if month is None:
        month = datetime.now().month
    month = max(1, min(12, int(month)))

    preset = OCCASION_PRESETS.get(occasion, OCCASION_PRESETS["wedding"])
    fest = preset["festival_flag"]
    wed = preset["wedding_season"]
    temp = 22 + (month % 6) * 2

    cat_to_idx = {cat: idx for idx, cat in enumerate(categories)}
    X, y = [], []
    cat_avg = {}
    for rec in records:
        cat = rec["category"]
        if cat not in cat_to_idx:
            continue
        X.append([
            cat_to_idx[cat],
            rec.get("month", 1),
            rec.get("festival_flag", 0),
            rec.get("wedding_season", 0),
            rec.get("avg_temp_c", 25),
        ])
        y.append(rec.get("units_sold", 100))
        cat_avg.setdefault(cat, []).append(rec.get("units_sold", 100))

    model = RandomForestRegressor(n_estimators=80, random_state=42)
    model.fit(np.array(X, dtype=float), np.array(y, dtype=float))

    predictions = []
    for cat in categories:
        idx = cat_to_idx[cat]
        baseline = float(np.mean(cat_avg.get(cat, [300])))
        pred = float(model.predict(np.array([[idx, month, fest, wed, temp]], dtype=float))[0])

        if occasion == "valentine" and cat in ("Rose", "Lily", "Gerbera"):
            pred *= 1.18
        elif occasion == "diwali" and cat in ("Marigold (Chendu Hoovu)", "Lotus", "Chrysanthemum (Chamanthi)"):
            pred *= 1.15
        elif occasion == "ugadi" and cat in ("Jasmine (Mallige)", "Kanakambara", "Crossandra"):
            pred *= 1.14

        pred_int = max(50, int(round(pred)))
        surge_pct = round(((pred_int - baseline) / max(1.0, baseline)) * 100, 1)

        if surge_pct >= 25:
            level = "High Surge"
            stock_tip = f"Increase farm harvest stock by +{min(70, int(surge_pct) + 10)}%"
            price_tip = "Expected +12% to +20% mandi rate rise"
        elif surge_pct >= 8:
            level = "Elevated"
            stock_tip = f"Add +{int(surge_pct) + 5}% harvest buffer"
            price_tip = "Expected +5% to +10% price firmness"
        else:
            level = "Steady"
            stock_tip = "Maintain normal daily harvest volume"
            price_tip = "Stable market pricing expected"

        predictions.append({
            "category": cat,
            "baseline_units": int(round(baseline)),
            "predicted_units": pred_int,
            "surge_pct": surge_pct,
            "demand_level": level,
            "stock_tip": stock_tip,
            "price_tip": price_tip,
        })

    predictions.sort(key=lambda x: x["surge_pct"], reverse=True)
    return {
        "month": month,
        "occasion": occasion,
        "occasion_label": preset["label"],
        "occasion_note": preset["multiplier_note"],
        "model_info": "Scikit-Learn RandomForestRegressor trained on 120 MongoDB seasonal & festival sales records",
        "predictions": predictions,
    }
