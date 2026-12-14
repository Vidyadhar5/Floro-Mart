import os
import math
from datetime import datetime, timezone
from bson import ObjectId
from config import Config


CITY_COORDS = {
    "bengaluru": (12.9716, 77.5946),
    "mysuru": (12.2958, 76.6394),
    "hosur": (12.7409, 77.8253),
    "doddaballapur": (13.2927, 77.5389),
    "chikkaballapur": (13.4355, 77.7315),
    "devanahalli": (13.2472, 77.7131),
    "kolar": (13.1367, 78.1292),
    "ramanagara": (12.7209, 77.2799),
    "madurai": (9.9252, 78.1198),
    "pune": (18.5204, 73.8567),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "tumakuru": (13.3379, 77.1173),
}

COLOR_IMAGE_MAP = {
    ("Rose", "red"): "/static/images/flowers/red-rose.png",
    ("Rose", "pink"): "/static/images/flowers/pink-rose.png",
    ("Rose", "yellow"): "/static/images/flowers/yellow-rose.png",
    ("Rose", "white"): "/static/images/flowers/white-rose.png",
    ("Rose", "orange"): "/static/images/flowers/orange-rose.png",
    ("Rose", "purple"): "/static/images/flowers/purple-rose.png",
    ("Rose", "peach"): "/static/images/flowers/peach-rose.png",
    ("Jasmine (Mallige)", "white"): "/static/images/flowers/white-jasmine.png",
    ("Marigold (Chendu Hoovu)", "orange"): "/static/images/flowers/orange-marigold.png",
    ("Marigold (Chendu Hoovu)", "yellow"): "/static/images/flowers/yellow-marigold.png",
    ("Chrysanthemum (Chamanthi)", "white"): "/static/images/flowers/white-chrysanthemum.png",
    ("Chrysanthemum (Chamanthi)", "yellow"): "/static/images/flowers/yellow-chrysanthemum.png",
    ("Chrysanthemum (Chamanthi)", "purple"): "/static/images/flowers/purple-chrysanthemum.png",
    ("Lotus", "pink"): "/static/images/flowers/pink-lotus.png",
    ("Lotus", "white"): "/static/images/flowers/white-lotus.png",
    ("Lily", "pink"): "/static/images/flowers/pink-lily.png",
    ("Lily", "white"): "/static/images/flowers/white-lily.png",
    ("Lily", "orange"): "/static/images/flowers/orange-lily.png",
    ("Sunflower", "yellow"): "/static/images/flowers/yellow-sunflower.png",
    ("Kanakambara", "orange"): "/static/images/flowers/orange-kanakambara.png",
    ("Gerbera", "pink"): "/static/images/flowers/pink-gerbera.png",
    ("Gerbera", "red"): "/static/images/flowers/red-gerbera.png",
    ("Gerbera", "yellow"): "/static/images/flowers/yellow-gerbera.png",
    ("Crossandra", "orange"): "/static/images/flowers/orange-crossandra.png",
    ("Crossandra", "yellow"): "/static/images/flowers/yellow-crossandra.png",
    ("Orchid", "purple"): "/static/images/flowers/purple-orchid.png",
    ("Orchid", "white"): "/static/images/flowers/white-orchid.png",
    ("Tulip", "red"): "/static/images/flowers/red-tulip.png",
    ("Tulip", "yellow"): "/static/images/flowers/yellow-tulip.png",
    ("Tuberose (Rajnigandha)", "white"): "/static/images/flowers/white-tuberose.png",
    ("Hibiscus (Dasavala)", "red"): "/static/images/flowers/red-hibiscus.png",
    ("Carnation", "pink"): "/static/images/flowers/pink-carnation.png",
}

CATEGORY_DEFAULT_IMAGE = {
    "Rose": "/static/images/flowers/red-rose.png",
    "Jasmine (Mallige)": "/static/images/flowers/white-jasmine.png",
    "Marigold (Chendu Hoovu)": "/static/images/flowers/orange-marigold.png",
    "Chrysanthemum (Chamanthi)": "/static/images/flowers/yellow-chrysanthemum.png",
    "Lotus": "/static/images/flowers/pink-lotus.png",
    "Lily": "/static/images/flowers/pink-lily.png",
    "Sunflower": "/static/images/flowers/yellow-sunflower.png",
    "Kanakambara": "/static/images/flowers/orange-kanakambara.png",
    "Gerbera": "/static/images/flowers/pink-gerbera.png",
    "Crossandra": "/static/images/flowers/orange-crossandra.png",
    "Orchid": "/static/images/flowers/purple-orchid.png",
    "Tulip": "/static/images/flowers/red-tulip.png",
    "Tuberose (Rajnigandha)": "/static/images/flowers/white-tuberose.png",
    "Hibiscus (Dasavala)": "/static/images/flowers/red-hibiscus.png",
    "Carnation": "/static/images/flowers/pink-carnation.png",
}


def resolve_flower_image(category: str, name: str, color: str = "") -> str:
    """Resolve an exact real flower photo matching both flower category and color/name."""
    text = f"{color} {name}".lower()
    detected = ""
    for c in ("red", "pink", "yellow", "white", "orange", "purple", "peach"):
        if c in text:
            detected = c
            break
    if not detected and "golden" in text:
        detected = "yellow"
    if not detected and ("coral" in text or "apricot" in text or "saffron" in text):
        detected = "orange"
    if not detected and "crimson" in text:
        detected = "red"

    if (category, detected) in COLOR_IMAGE_MAP:
        return COLOR_IMAGE_MAP[(category, detected)]
    return CATEGORY_DEFAULT_IMAGE.get(category, "/static/images/flowers/red-rose.png")


def allowed_file(filename: str) -> bool:
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS
    )


def serialize_doc(doc):
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(item) for item in doc]
    if isinstance(doc, dict):
        result = {}
        for k, v in doc.items():
            if isinstance(v, ObjectId):
                result[k] = str(v)
            elif isinstance(v, datetime):
                result[k] = v.isoformat()
            elif isinstance(v, (dict, list)):
                result[k] = serialize_doc(v)
            else:
                result[k] = v
        return result
    if isinstance(doc, ObjectId):
        return str(doc)
    if isinstance(doc, datetime):
        return doc.isoformat()
    return doc


def parse_object_id(value: str):
    try:
        return ObjectId(value)
    except Exception:
        return None


def compute_freshness(harvest_date_str: str, shelf_life_days: int = 4) -> dict:
    now = datetime.now(timezone.utc)
    try:
        if "T" in harvest_date_str:
            dt = datetime.fromisoformat(harvest_date_str.replace("Z", "+00:00"))
        else:
            dt = datetime.strptime(harvest_date_str[:10], "%Y-%m-%d").replace(
                hour=5, minute=30, tzinfo=timezone.utc
            )
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    except Exception:
        dt = now

    hours_old = max(0.0, (now - dt).total_seconds() / 3600.0)
    shelf_hours = max(24.0, float(shelf_life_days or 4) * 24.0)
    pct = max(25, min(99, int(round(100 - (hours_old / shelf_hours) * 70))))

    if hours_old < 24:
        age_text = "Harvested Today"
        badge = "fresh-peak"
    elif hours_old < 48:
        age_text = "Harvested Yesterday"
        badge = "fresh-good"
    else:
        days = int(hours_old // 24)
        age_text = f"Harvested {days}d ago"
        badge = "fresh-fair" if pct >= 55 else "fresh-low"

    return {
        "freshness_pct": pct,
        "age_text": age_text,
        "badge_class": badge,
        "harvest_display": dt.strftime("%d %b %Y"),
    }


def estimate_distance_km(city_a: str, city_b: str) -> float:
    if not city_a or not city_b:
        return 25.0
    a = CITY_COORDS.get(city_a.strip().lower())
    b = CITY_COORDS.get(city_b.strip().lower())
    if not a or not b:
        return 12.0 if city_a.strip().lower() == city_b.strip().lower() else 38.0
    if a == b:
        return 4.5
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    km = 2 * 6371 * math.asin(math.sqrt(h))
    return round(km * 1.18, 1)


def ensure_upload_dir():
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
