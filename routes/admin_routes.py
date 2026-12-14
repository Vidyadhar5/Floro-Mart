from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from db import get_db
from services.auth_service import login_required
from services.notification_service import broadcast_seller_alert, create_notification
from utils.helpers import parse_object_id, serialize_doc

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/overview", methods=["GET"])
@login_required(roles=["admin"])
def admin_overview():
    db = get_db()
    total_buyers = db.users.count_documents({"role": "buyer"})
    total_sellers = db.users.count_documents({"role": "seller"})
    verified_sellers = db.users.count_documents({"role": "seller", "verified": True})
    pending_sellers = db.users.count_documents({"role": "seller", "verified": False})
    total_flowers = db.flowers.count_documents({})
    total_categories = db.categories.count_documents({})
    open_complaints = db.complaints.count_documents({"status": {"$ne": "Resolved"}})

    orders = list(db.orders.find({}))
    total_orders = len(orders)
    non_cancelled = [o for o in orders if o.get("status") != "Cancelled"]
    total_revenue = round(sum(float(o.get("total", 0)) for o in non_cancelled), 2)
    farmer_earnings = round(sum(float(o.get("farmer_earnings", 0)) for o in non_cancelled), 2)
    buyer_savings = round(sum(float(o.get("middleman_savings", 0)) for o in non_cancelled), 2)
    paid_revenue = round(
        sum(float(o.get("total", 0)) for o in non_cancelled if o.get("payment_status") == "paid"),
        2,
    )

    status_counts = {}
    category_sales = {}
    for o in orders:
        st = o.get("status", "Pending")
        status_counts[st] = status_counts.get(st, 0) + 1
        if st != "Cancelled":
            for item in o.get("items", []):
                cat = item.get("category", "Other")
                category_sales[cat] = round(category_sales.get(cat, 0) + float(item.get("line_total", 0)), 2)

    return jsonify({
        "stats": {
            "total_buyers": total_buyers,
            "total_sellers": total_sellers,
            "verified_sellers": verified_sellers,
            "pending_sellers": pending_sellers,
            "total_flowers": total_flowers,
            "total_categories": total_categories,
            "total_orders": total_orders,
            "total_revenue": total_revenue,
            "paid_revenue": paid_revenue,
            "farmer_earnings": farmer_earnings,
            "buyer_savings": buyer_savings,
            "open_complaints": open_complaints,
        },
        "status_counts": status_counts,
        "category_sales": category_sales,
    })


@admin_bp.route("/users", methods=["GET"])
@login_required(roles=["admin"])
def admin_list_users():
    db = get_db()
    role = (request.args.get("role") or "").strip()
    query = {}
    if role and role != "all":
        query["role"] = role
    users = list(db.users.find(query, {"password_hash": 0, "reset_code": 0}).sort("created_at", -1))
    return jsonify({"users": serialize_doc(users)})


@admin_bp.route("/users/<user_id>", methods=["PUT"])
@login_required(roles=["admin"])
def admin_update_user(user_id):
    oid = parse_object_id(user_id)
    if not oid:
        return jsonify({"error": "Invalid user ID"}), 400

    db = get_db()
    target = db.users.find_one({"_id": oid})
    if not target:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True) or {}
    updates = {}
    if "verified" in data:
        updates["verified"] = bool(data["verified"])
    if "active" in data:
        updates["active"] = bool(data["active"])

    if updates:
        db.users.update_one({"_id": oid}, {"$set": updates})
        if target.get("role") == "seller" and "verified" in updates:
            db.flowers.update_many(
                {"seller_id": oid},
                {"$set": {"seller_verified": updates["verified"]}},
            )
            create_notification(
                oid,
                "Seller Verification Updated",
                "Congratulations! Your farm account is now Verified by Admin."
                if updates["verified"]
                else "Your seller verification badge was revoked by Admin.",
                ntype="account",
            )

    updated = db.users.find_one({"_id": oid}, {"password_hash": 0, "reset_code": 0})
    return jsonify({"message": "User updated", "user": serialize_doc(updated)})


@admin_bp.route("/categories", methods=["POST"])
@login_required(roles=["admin"])
def admin_create_category():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    local_name = (data.get("local_name") or name).strip()
    season = (data.get("season") or "Year-round").strip()
    description = (data.get("description") or "").strip()

    if not name:
        return jsonify({"error": "Category name is required"}), 400

    db = get_db()
    if db.categories.find_one({"name": name}):
        return jsonify({"error": "Category already exists"}), 409

    slug = name.lower().split("(")[0].strip().replace(" ", "-")
    doc = {
        "name": name,
        "slug": slug,
        "local_name": local_name,
        "season": season,
        "description": description or f"Fresh {name} flowers direct from local farms.",
        "image_url": "/static/images/flowers/red-rose.png",
        "active": True,
        "created_at": datetime.now(timezone.utc),
    }
    res = db.categories.insert_one(doc)
    doc["_id"] = res.inserted_id
    return jsonify({"message": "Category created", "category": serialize_doc(doc)}), 201


@admin_bp.route("/categories/<cat_id>", methods=["PUT"])
@login_required(roles=["admin"])
def admin_update_category(cat_id):
    oid = parse_object_id(cat_id)
    if not oid:
        return jsonify({"error": "Invalid category ID"}), 400
    data = request.get_json(silent=True) or {}
    updates = {}
    for field in ("name", "local_name", "season", "description"):
        if field in data and data[field] is not None:
            updates[field] = str(data[field]).strip()
    if "active" in data:
        updates["active"] = bool(data["active"])

    db = get_db()
    db.categories.update_one({"_id": oid}, {"$set": updates})
    updated = db.categories.find_one({"_id": oid})
    return jsonify({"message": "Category updated", "category": serialize_doc(updated)})


@admin_bp.route("/orders", methods=["GET"])
@login_required(roles=["admin"])
def admin_orders():
    db = get_db()
    status = (request.args.get("status") or "").strip()
    q = {} if not status or status == "all" else {"status": status}
    orders = list(db.orders.find(q).sort("created_at", -1))
    return jsonify({"orders": serialize_doc(orders)})


@admin_bp.route("/orders/<order_id>", methods=["PUT"])
@login_required(roles=["admin"])
def admin_update_order(order_id):
    oid = parse_object_id(order_id)
    if not oid:
        return jsonify({"error": "Invalid order ID"}), 400
    data = request.get_json(silent=True) or {}
    updates = {"updated_at": datetime.now(timezone.utc)}
    if "payment_status" in data:
        updates["payment_status"] = data["payment_status"]
    if "status" in data:
        updates["status"] = data["status"]

    db = get_db()
    db.orders.update_one({"_id": oid}, {"$set": updates})
    updated = db.orders.find_one({"_id": oid})
    return jsonify({"message": "Order record updated", "order": serialize_doc(updated)})


@admin_bp.route("/complaints", methods=["GET"])
@login_required(roles=["admin"])
def admin_complaints():
    db = get_db()
    rows = list(db.complaints.find({}).sort("created_at", -1))
    return jsonify({"complaints": serialize_doc(rows)})


@admin_bp.route("/complaints/<comp_id>", methods=["PUT"])
@login_required(roles=["admin"])
def admin_resolve_complaint(comp_id):
    oid = parse_object_id(comp_id)
    if not oid:
        return jsonify({"error": "Invalid complaint ID"}), 400
    db = get_db()
    comp = db.complaints.find_one({"_id": oid})
    if not comp:
        return jsonify({"error": "Complaint not found"}), 404

    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "Resolved").strip()
    reply = (data.get("admin_reply") or "").strip()

    db.complaints.update_one(
        {"_id": oid},
        {"$set": {"status": status, "admin_reply": reply, "updated_at": datetime.now(timezone.utc)}},
    )
    if comp.get("user_id"):
        create_notification(
            comp["user_id"],
            f"Support Ticket {status}",
            f"Admin replied to '{comp['subject']}': {reply or 'Ticket updated.'}",
            ntype="support",
        )
    updated = db.complaints.find_one({"_id": oid})
    return jsonify({"message": "Complaint updated", "complaint": serialize_doc(updated)})


@admin_bp.route("/market-prices", methods=["POST"])
@login_required(roles=["admin"])
def admin_upsert_market_price():
    data = request.get_json(silent=True) or {}
    category = (data.get("category") or "").strip()
    market_name = (data.get("market_name") or "").strip()
    unit = (data.get("unit") or "kg").strip()
    try:
        min_p = float(data.get("min_price") or 0)
        modal_p = float(data.get("modal_price") or 0)
        max_p = float(data.get("max_price") or 0)
    except ValueError:
        return jsonify({"error": "Invalid prices"}), 400

    if not category or not market_name or modal_p <= 0:
        return jsonify({"error": "Category, market name, and modal price are required"}), 400

    db = get_db()
    existing = db.market_prices.find_one({"category": category, "market_name": market_name})
    prev_modal = existing["modal_price"] if existing else modal_p
    change_pct = round(((modal_p - prev_modal) / max(1.0, prev_modal)) * 100, 1)
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")

    db.market_prices.update_one(
        {"category": category, "market_name": market_name},
        {
            "$set": {
                "min_price": min_p or round(modal_p * 0.85),
                "modal_price": modal_p,
                "max_price": max_p or round(modal_p * 1.15),
                "prev_modal_price": prev_modal,
                "change_pct": change_pct,
                "unit": unit,
                "date": today_str,
                "updated_at": now,
            }
        },
        upsert=True,
    )
    if abs(change_pct) >= 5:
        broadcast_seller_alert(
            f"Market Rate Update: {category}",
            f"{market_name} modal price is now Rs {modal_p}/{unit} ({change_pct:+.1f}%).",
        )
    return jsonify({"message": "Daily market rate saved"})
