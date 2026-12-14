import os
import uuid
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from werkzeug.utils import secure_filename
from config import Config
from db import get_db
from services.auth_service import get_current_user, login_required
from services.demand_predictor import predict_flower_demand
from utils.helpers import (
    allowed_file,
    compute_freshness,
    ensure_upload_dir,
    estimate_distance_km,
    parse_object_id,
    resolve_flower_image,
    serialize_doc,
)

flower_bp = Blueprint("flowers", __name__, url_prefix="/api")


def _enrich_flower(doc: dict, buyer_city: str = "Bengaluru") -> dict:
    item = serialize_doc(doc)
    item["freshness"] = compute_freshness(
        item.get("harvest_date", ""), item.get("shelf_life_days", 4)
    )
    item["distance_km"] = estimate_distance_km(buyer_city, item.get("city", ""))
    price = float(item.get("price") or 0)
    ref = float(item.get("market_reference_price") or round(price * 1.28))
    item["middleman_savings"] = max(0, int(round(ref - price)))
    item["savings_pct"] = int(round(((ref - price) / max(1.0, ref)) * 100)) if ref > price else 0
    return item


def _save_uploaded_image(file_storage) -> str:
    if not file_storage or not file_storage.filename:
        return ""
    if not allowed_file(file_storage.filename):
        raise ValueError("Unsupported image format. Use PNG, JPG, JPEG, WEBP, or GIF.")
    ensure_upload_dir()
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    fname = f"flower_{uuid.uuid4().hex[:12]}.{ext}"
    safe_name = secure_filename(fname)
    dest = os.path.join(Config.UPLOAD_FOLDER, safe_name)
    file_storage.save(dest)
    return f"/static/uploads/{safe_name}"


@flower_bp.route("/categories", methods=["GET"])
def list_categories():
    db = get_db()
    include_inactive = request.args.get("all") == "1"
    query = {} if include_inactive else {"active": True}
    cats = list(db.categories.find(query).sort("name", 1))
    return jsonify({"categories": serialize_doc(cats)})


@flower_bp.route("/flowers", methods=["GET"])
def list_flowers():
    db = get_db()
    user = get_current_user()
    buyer_city = (request.args.get("buyer_city") or (user.get("city") if user else "Bengaluru") or "Bengaluru")

    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    color = (request.args.get("color") or "").strip()
    city = (request.args.get("city") or "").strip()
    seller_id = (request.args.get("seller_id") or "").strip()
    bulk_only = request.args.get("bulk_only") == "1"
    include_all = request.args.get("include_all") == "1"
    min_price = request.args.get("min_price")
    max_price = request.args.get("max_price")
    sort_by = request.args.get("sort") or "featured"

    query = {}
    if not include_all:
        query["active"] = True
        query["stock_qty"] = {"$gt": 0}
    if category and category.lower() != "all":
        query["category"] = category
    if color and color.lower() != "all":
        query["color"] = {"$regex": f"^{color}$", "$options": "i"}
    if city and city.lower() != "all":
        query["city"] = {"$regex": city, "$options": "i"}
    if seller_id:
        oid = parse_object_id(seller_id)
        if oid:
            query["seller_id"] = oid
    if bulk_only:
        query["bulk_available"] = True
    if q:
        query["$or"] = [
            {"name": {"$regex": q, "$options": "i"}},
            {"category": {"$regex": q, "$options": "i"}},
            {"color": {"$regex": q, "$options": "i"}},
            {"variety": {"$regex": q, "$options": "i"}},
            {"farm_name": {"$regex": q, "$options": "i"}},
            {"city": {"$regex": q, "$options": "i"}},
        ]
    price_filter = {}
    if min_price not in (None, ""):
        try:
            price_filter["$gte"] = float(min_price)
        except ValueError:
            pass
    if max_price not in (None, ""):
        try:
            price_filter["$lte"] = float(max_price)
        except ValueError:
            pass
    if price_filter:
        query["price"] = price_filter

    raw = list(db.flowers.find(query))
    items = [_enrich_flower(doc, buyer_city) for doc in raw]

    if sort_by == "price_asc":
        items.sort(key=lambda x: x["price"])
    elif sort_by == "price_desc":
        items.sort(key=lambda x: x["price"], reverse=True)
    elif sort_by == "rating":
        items.sort(key=lambda x: x.get("rating", 0), reverse=True)
    elif sort_by == "freshness":
        items.sort(key=lambda x: x["freshness"]["freshness_pct"], reverse=True)
    elif sort_by == "nearest":
        items.sort(key=lambda x: x["distance_km"])
    else:
        items.sort(key=lambda x: (1 if x.get("featured") else 0, x["freshness"]["freshness_pct"]), reverse=True)

    return jsonify({"flowers": items, "buyer_city": buyer_city})


@flower_bp.route("/flowers/<flower_id>", methods=["GET"])
def get_flower(flower_id):
    oid = parse_object_id(flower_id)
    if not oid:
        return jsonify({"error": "Invalid flower ID"}), 400
    db = get_db()
    doc = db.flowers.find_one({"_id": oid})
    if not doc:
        return jsonify({"error": "Flower not found"}), 404

    user = get_current_user()
    buyer_city = request.args.get("buyer_city") or (user.get("city") if user else "Bengaluru")
    flower = _enrich_flower(doc, buyer_city)

    comp_docs = list(
        db.flowers.find({
            "category": doc["category"],
            "active": True,
            "stock_qty": {"$gt": 0},
        }).sort("price", 1)
    )
    comparisons = [_enrich_flower(c, buyer_city) for c in comp_docs]

    reviews = serialize_doc(
        list(db.reviews.find({"flower_id": oid}).sort("created_at", -1).limit(20))
    )

    return jsonify({
        "flower": flower,
        "comparisons": comparisons,
        "reviews": reviews,
    })


@flower_bp.route("/flowers", methods=["POST"])
@login_required(roles=["seller", "admin"])
def create_flower():
    user = get_current_user()
    db = get_db()

    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form
        image_file = request.files.get("image")
    else:
        data = request.get_json(silent=True) or {}
        image_file = None

    name = (data.get("name") or "").strip()
    category = (data.get("category") or "").strip()
    color = (data.get("color") or "").strip()
    variety = (data.get("variety") or "Farm Fresh Grade").strip()
    unit = (data.get("unit") or "kg").strip().lower()
    freshness_grade = (data.get("freshness_grade") or "Grade A Morning Harvest").strip()
    harvest_date = (data.get("harvest_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")).strip()
    seasonal_availability = (data.get("seasonal_availability") or "Year-round").strip()
    description = (data.get("description") or "").strip()

    if not color:
        for c in ("Red", "Pink", "Yellow", "White", "Orange", "Purple"):
            if c.lower() in name.lower():
                color = c
                break
        if not color:
            color = "Natural"

    try:
        price = float(data.get("price") or 0)
        stock_qty = float(data.get("stock_qty") or 0)
        shelf_life_days = int(data.get("shelf_life_days") or 4)
        min_bulk_qty = float(data.get("min_bulk_qty") or 10)
        bulk_discount_pct = float(data.get("bulk_discount_pct") or 15)
    except ValueError:
        return jsonify({"error": "Invalid numeric values for price, stock, or bulk fields"}), 400

    bulk_available = str(data.get("bulk_available", "true")).lower() in ("true", "1", "yes", "on")

    if not name or not category or price <= 0 or stock_qty < 0:
        return jsonify({"error": "Flower name, category, positive price, and valid stock quantity are required"}), 400
    if unit not in ("kg", "bundle", "piece", "dozen"):
        return jsonify({"error": "Unit must be kg, bundle, piece, or dozen"}), 400

    image_url = (data.get("image_url") or "").strip()
    if image_file and image_file.filename:
        try:
            image_url = _save_uploaded_image(image_file)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
    if not image_url:
        image_url = resolve_flower_image(category, name, color)

    now = datetime.now(timezone.utc)
    doc = {
        "seller_id": user["_id"],
        "seller_name": user.get("name"),
        "farm_name": user.get("farm_name") or user.get("name"),
        "seller_verified": bool(user.get("verified", False)),
        "city": (data.get("city") or user.get("city") or "Bengaluru").strip(),
        "pincode": (data.get("pincode") or user.get("pincode") or "").strip(),
        "name": name,
        "category": category,
        "color": color,
        "variety": variety,
        "price": round(price, 2),
        "market_reference_price": int(round(price * 1.28)),
        "unit": unit,
        "stock_qty": round(stock_qty, 2),
        "freshness_grade": freshness_grade,
        "harvest_date": harvest_date,
        "shelf_life_days": shelf_life_days,
        "seasonal_availability": seasonal_availability,
        "bulk_available": bulk_available,
        "min_bulk_qty": min_bulk_qty,
        "bulk_discount_pct": min(50.0, max(0.0, bulk_discount_pct)),
        "image_url": image_url,
        "featured": False,
        "active": True,
        "rating": float(user.get("rating") or 5.0),
        "review_count": 0,
        "description": description or f"Fresh {name} directly from {user.get('farm_name') or 'local farm'}.",
        "created_at": now,
        "updated_at": now,
    }
    res = db.flowers.insert_one(doc)
    doc["_id"] = res.inserted_id
    return jsonify({"message": "Flower listed successfully", "flower": _enrich_flower(doc)}), 201


@flower_bp.route("/flowers/<flower_id>", methods=["PUT"])
@login_required(roles=["seller", "admin"])
def update_flower(flower_id):
    oid = parse_object_id(flower_id)
    if not oid:
        return jsonify({"error": "Invalid flower ID"}), 400
    db = get_db()
    existing = db.flowers.find_one({"_id": oid})
    if not existing:
        return jsonify({"error": "Flower not found"}), 404

    user = get_current_user()
    if user.get("role") != "admin" and existing["seller_id"] != user["_id"]:
        return jsonify({"error": "You can only update your own flower listings"}), 403

    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form
        image_file = request.files.get("image")
    else:
        data = request.get_json(silent=True) or {}
        image_file = None

    updates = {"updated_at": datetime.now(timezone.utc)}
    for field in ("name", "category", "color", "variety", "unit", "freshness_grade", "harvest_date", "seasonal_availability", "description", "city"):
        if field in data and data.get(field) not in (None, ""):
            updates[field] = str(data.get(field)).strip()

    for num_field in ("price", "stock_qty", "min_bulk_qty", "bulk_discount_pct"):
        if num_field in data and data.get(num_field) not in (None, ""):
            try:
                val = float(data.get(num_field))
                if num_field == "price" and val <= 0:
                    return jsonify({"error": "Price must be positive"}), 400
                updates[num_field] = round(val, 2)
                if num_field == "price":
                    updates["market_reference_price"] = int(round(val * 1.28))
            except ValueError:
                return jsonify({"error": f"Invalid number for {num_field}"}), 400

    if "shelf_life_days" in data and data.get("shelf_life_days") not in (None, ""):
        try:
            updates["shelf_life_days"] = int(data.get("shelf_life_days"))
        except ValueError:
            pass

    if "bulk_available" in data:
        updates["bulk_available"] = str(data.get("bulk_available")).lower() in ("true", "1", "yes", "on")
    if "active" in data:
        updates["active"] = str(data.get("active")).lower() in ("true", "1", "yes", "on")

    if image_file and image_file.filename:
        try:
            updates["image_url"] = _save_uploaded_image(image_file)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
    elif ("color" in updates or "name" in updates or "category" in updates) and existing.get("image_url", "").startswith("/static/images/flowers/"):
        updates["image_url"] = resolve_flower_image(
            updates.get("category", existing.get("category", "")),
            updates.get("name", existing.get("name", "")),
            updates.get("color", existing.get("color", "")),
        )

    db.flowers.update_one({"_id": oid}, {"$set": updates})
    updated = db.flowers.find_one({"_id": oid})
    return jsonify({"message": "Flower updated successfully", "flower": _enrich_flower(updated)})


@flower_bp.route("/flowers/<flower_id>", methods=["DELETE"])
@login_required(roles=["seller", "admin"])
def delete_flower(flower_id):
    oid = parse_object_id(flower_id)
    if not oid:
        return jsonify({"error": "Invalid flower ID"}), 400
    db = get_db()
    existing = db.flowers.find_one({"_id": oid})
    if not existing:
        return jsonify({"error": "Flower not found"}), 404

    user = get_current_user()
    if user.get("role") != "admin" and existing["seller_id"] != user["_id"]:
        return jsonify({"error": "You can only delete your own listings"}), 403

    db.flowers.delete_one({"_id": oid})
    return jsonify({"message": "Flower listing deleted"})


@flower_bp.route("/compare", methods=["GET"])
def compare_flowers():
    db = get_db()
    user = get_current_user()
    buyer_city = request.args.get("buyer_city") or (user.get("city") if user else "Bengaluru")
    category = (request.args.get("category") or "").strip()
    q = (request.args.get("q") or "").strip()

    query = {"active": True, "stock_qty": {"$gt": 0}}
    if category and category.lower() != "all":
        query["category"] = category
    if q:
        query["$or"] = [
            {"name": {"$regex": q, "$options": "i"}},
            {"category": {"$regex": q, "$options": "i"}},
            {"color": {"$regex": q, "$options": "i"}},
        ]

    docs = list(db.flowers.find(query).sort("price", 1))
    enriched = [_enrich_flower(d, buyer_city) for d in docs]

    grouped = {}
    for item in enriched:
        grouped.setdefault(item["category"], []).append(item)

    return jsonify({
        "buyer_city": buyer_city,
        "comparisons": enriched,
        "grouped": grouped,
    })


@flower_bp.route("/market-prices", methods=["GET"])
def get_market_prices():
    db = get_db()
    category = (request.args.get("category") or "").strip()
    market = (request.args.get("market") or "").strip()

    query = {}
    if category and category.lower() != "all":
        query["category"] = category
    if market and market.lower() != "all":
        query["market_name"] = {"$regex": market, "$options": "i"}

    rates = list(db.market_prices.find(query).sort("category", 1))
    for r in rates:
        direct = db.flowers.find_one(
            {"category": r["category"], "active": True, "stock_qty": {"$gt": 0}},
            sort=[("price", 1)],
        )
        r["direct_farmer_min"] = direct["price"] if direct else None
        r["direct_unit"] = direct["unit"] if direct else r["unit"]

    return jsonify({"market_prices": serialize_doc(rates)})


@flower_bp.route("/demand-prediction", methods=["GET"])
def get_demand_prediction():
    month = request.args.get("month")
    occasion = request.args.get("occasion") or "wedding"
    result = predict_flower_demand(month=int(month) if month else None, occasion=occasion)
    return jsonify(result)


@flower_bp.route("/sellers/nearby", methods=["GET"])
def get_nearby_sellers():
    db = get_db()
    user = get_current_user()
    buyer_city = request.args.get("city") or (user.get("city") if user else "Bengaluru")

    sellers = list(db.users.find({"role": "seller", "active": True}, {"password_hash": 0, "reset_code": 0}))
    results = []
    for s in sellers:
        item = serialize_doc(s)
        item["distance_km"] = estimate_distance_km(buyer_city, s.get("city", ""))
        item["flower_count"] = db.flowers.count_documents({"seller_id": s["_id"], "active": True, "stock_qty": {"$gt": 0}})
        results.append(item)

    results.sort(key=lambda x: x["distance_km"])
    return jsonify({"buyer_city": buyer_city, "sellers": results})


@flower_bp.route("/flowers/<flower_id>/quick-update", methods=["PATCH"])
@login_required(roles=["seller", "admin"])
def quick_update_flower(flower_id):
    oid = parse_object_id(flower_id)
    if not oid:
        return jsonify({"error": "Invalid flower ID"}), 400
    db = get_db()
    existing = db.flowers.find_one({"_id": oid})
    if not existing:
        return jsonify({"error": "Flower not found"}), 404
    user = get_current_user()
    if user.get("role") != "admin" and existing["seller_id"] != user["_id"]:
        return jsonify({"error": "You can only modify your own listings"}), 403

    data = request.get_json(silent=True) or {}
    updates = {"updated_at": datetime.now(timezone.utc)}

    if "active" in data:
        updates["active"] = bool(data["active"])
    if "price" in data and data["price"] not in (None, ""):
        try:
            price = float(data["price"])
            if price <= 0:
                return jsonify({"error": "Price must be positive"}), 400
            updates["price"] = round(price, 2)
            updates["market_reference_price"] = int(round(price * 1.28))
        except ValueError:
            return jsonify({"error": "Invalid price"}), 400
    if "stock_qty" in data and data["stock_qty"] not in (None, ""):
        try:
            updates["stock_qty"] = max(0.0, round(float(data["stock_qty"]), 2))
        except ValueError:
            return jsonify({"error": "Invalid stock quantity"}), 400
    elif "stock_delta" in data and data["stock_delta"] not in (None, ""):
        try:
            delta = float(data["stock_delta"])
            updates["stock_qty"] = max(0.0, round(float(existing.get("stock_qty", 0)) + delta, 2))
        except ValueError:
            return jsonify({"error": "Invalid stock adjustment"}), 400

    db.flowers.update_one({"_id": oid}, {"$set": updates})
    updated = db.flowers.find_one({"_id": oid})
    return jsonify({"message": "Listing updated", "flower": _enrich_flower(updated)})


@flower_bp.route("/seller/analytics", methods=["GET"])
@login_required(roles=["seller", "admin"])
def seller_analytics():
    user = get_current_user()
    db = get_db()
    sid = user["_id"]

    flowers = list(db.flowers.find({"seller_id": sid}))
    orders = list(db.orders.find({"seller_id": sid}).sort("created_at", -1))
    reviews = list(db.reviews.find({"seller_id": sid}).sort("created_at", -1))

    active_listings = sum(1 for f in flowers if f.get("active", True) and float(f.get("stock_qty", 0)) > 0)
    paused_listings = sum(1 for f in flowers if not f.get("active", True))
    low_stock_flowers = [
        _enrich_flower(f) for f in flowers if float(f.get("stock_qty", 0)) < 15
    ]

    valid_orders = [o for o in orders if o.get("status") != "Cancelled"]
    total_earnings = round(sum(float(o.get("farmer_earnings") or o.get("total") or 0) for o in valid_orders), 2)
    paid_earnings = round(
        sum(float(o.get("farmer_earnings") or o.get("total") or 0) for o in valid_orders if o.get("payment_status") == "paid"),
        2,
    )
    pending_cod = round(max(0.0, total_earnings - paid_earnings), 2)

    status_counts = {}
    category_revenue = {}
    for o in orders:
        st = o.get("status", "Pending")
        status_counts[st] = status_counts.get(st, 0) + 1
        if st != "Cancelled":
            for it in o.get("items", []):
                cat = it.get("category", "Other")
                category_revenue[cat] = round(category_revenue.get(cat, 0.0) + float(it.get("line_total", 0)), 2)

    # Compare seller's flowers with Mandi modal prices
    mandi_docs = list(db.market_prices.find({}))
    mandi_by_cat = {}
    for m in mandi_docs:
        cat = m.get("category")
        if cat and cat not in mandi_by_cat:
            mandi_by_cat[cat] = m

    price_benchmarks = []
    for f in flowers:
        m = mandi_by_cat.get(f.get("category"))
        if m:
            modal = float(m.get("modal_price") or 0)
            my_price = float(f.get("price") or 0)
            diff_pct = round(((my_price - modal) / max(1.0, modal)) * 100, 1)
            price_benchmarks.append({
                "flower_id": str(f["_id"]),
                "name": f.get("name"),
                "category": f.get("category"),
                "unit": f.get("unit"),
                "my_price": my_price,
                "mandi_modal": modal,
                "mandi_market": m.get("market_name"),
                "diff_pct": diff_pct,
            })

    avg_rating = round(sum(r.get("rating", 5) for r in reviews) / len(reviews), 1) if reviews else float(user.get("rating") or 5.0)

    return jsonify({
        "stats": {
            "total_earnings": total_earnings,
            "paid_earnings": paid_earnings,
            "pending_cod": pending_cod,
            "total_orders": len(orders),
            "pending_orders": status_counts.get("Pending", 0),
            "active_orders": sum(status_counts.get(s, 0) for s in ("Pending", "Confirmed", "Packed", "Shipped")),
            "delivered_orders": status_counts.get("Delivered", 0),
            "total_listings": len(flowers),
            "active_listings": active_listings,
            "paused_listings": paused_listings,
            "low_stock_count": len(low_stock_flowers),
            "avg_rating": avg_rating,
            "review_count": len(reviews),
        },
        "status_counts": status_counts,
        "category_revenue": category_revenue,
        "low_stock_flowers": low_stock_flowers[:6],
        "price_benchmarks": price_benchmarks,
    })


@flower_bp.route("/seller/reviews", methods=["GET"])
@login_required(roles=["seller", "admin"])
def seller_reviews():
    user = get_current_user()
    db = get_db()
    reviews = list(db.reviews.find({"seller_id": user["_id"]}).sort("created_at", -1))
    flower_ids = list({r["flower_id"] for r in reviews if r.get("flower_id")})
    flower_map = {}
    if flower_ids:
        for f in db.flowers.find({"_id": {"$in": flower_ids}}):
            flower_map[str(f["_id"])] = {"name": f.get("name"), "image_url": f.get("image_url"), "category": f.get("category")}

    distribution = {str(k): 0 for k in range(1, 6)}
    enriched_reviews = []
    for r in reviews:
        item = serialize_doc(r)
        rating_int = max(1, min(5, int(item.get("rating", 5))))
        distribution[str(rating_int)] += 1
        finfo = flower_map.get(item.get("flower_id"), {})
        item["flower_name"] = finfo.get("name", "Flower Listing")
        item["flower_image"] = finfo.get("image_url", "")
        item["flower_category"] = finfo.get("category", "")
        enriched_reviews.append(item)

    avg_rating = round(sum(r.get("rating", 5) for r in reviews) / len(reviews), 1) if reviews else float(user.get("rating") or 5.0)
    return jsonify({
        "reviews": enriched_reviews,
        "total_reviews": len(enriched_reviews),
        "avg_rating": avg_rating,
        "distribution": distribution,
    })


@flower_bp.route("/sellers/<seller_id>", methods=["GET"])
def get_seller_storefront(seller_id):
    oid = parse_object_id(seller_id)
    if not oid:
        return jsonify({"error": "Invalid seller ID"}), 400
    db = get_db()
    seller = db.users.find_one({"_id": oid, "role": "seller", "active": True}, {"password_hash": 0, "reset_code": 0, "reset_expires": 0})
    if not seller:
        return jsonify({"error": "Farm not found"}), 404

    user = get_current_user()
    buyer_city = request.args.get("buyer_city") or (user.get("city") if user else "Bengaluru")
    seller_doc = serialize_doc(seller)
    seller_doc["distance_km"] = estimate_distance_km(buyer_city, seller_doc.get("city", ""))

    flowers = [_enrich_flower(f, buyer_city) for f in db.flowers.find({"seller_id": oid, "active": True, "stock_qty": {"$gt": 0}}).sort("featured", -1)]
    reviews = serialize_doc(list(db.reviews.find({"seller_id": oid}).sort("created_at", -1).limit(10)))
    return jsonify({"seller": seller_doc, "flowers": flowers, "reviews": reviews})
