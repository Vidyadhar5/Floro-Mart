import uuid
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from db import get_db
from services.auth_service import get_current_user, login_required
from services.notification_service import create_notification
from utils.helpers import parse_object_id, serialize_doc

order_bp = Blueprint("orders", __name__, url_prefix="/api")

ALLOWED_STATUSES = ["Pending", "Confirmed", "Packed", "Shipped", "Delivered", "Cancelled"]


def _compute_cart_summary(db, user_id):
    cart = db.carts.find_one({"user_id": user_id}) or {"items": []}
    detailed_items = []
    subtotal = 0.0
    bulk_discount = 0.0
    middleman_savings = 0.0

    for entry in cart.get("items", []):
        fid = entry.get("flower_id")
        flower = db.flowers.find_one({"_id": fid, "active": True})
        if not flower:
            continue
        qty = float(entry.get("quantity") or 1)
        unit_price = float(flower["price"])
        line_gross = unit_price * qty
        is_bulk = bool(flower.get("bulk_available")) and qty >= float(flower.get("min_bulk_qty") or 10)
        disc_pct = float(flower.get("bulk_discount_pct") or 0) if is_bulk else 0.0
        line_disc = round(line_gross * (disc_pct / 100.0), 2)
        line_net = round(line_gross - line_disc, 2)
        ref_price = float(flower.get("market_reference_price") or round(unit_price * 1.28))
        savings = max(0.0, (ref_price * qty) - line_net)

        subtotal += line_gross
        bulk_discount += line_disc
        middleman_savings += savings

        detailed_items.append({
            "flower_id": str(flower["_id"]),
            "seller_id": str(flower["seller_id"]),
            "seller_name": flower.get("seller_name"),
            "farm_name": flower.get("farm_name"),
            "name": flower["name"],
            "category": flower["category"],
            "color": flower.get("color", ""),
            "unit": flower["unit"],
            "unit_price": unit_price,
            "stock_qty": flower["stock_qty"],
            "quantity": qty,
            "bulk_available": flower.get("bulk_available", False),
            "min_bulk_qty": flower.get("min_bulk_qty", 10),
            "bulk_discount_pct": flower.get("bulk_discount_pct", 0),
            "is_bulk": is_bulk,
            "line_gross": round(line_gross, 2),
            "line_discount": line_disc,
            "line_total": line_net,
            "image_url": flower.get("image_url"),
        })

    net_subtotal = round(subtotal - bulk_discount, 2)
    delivery_fee = 0.0 if (net_subtotal == 0 or net_subtotal >= 1000) else 45.0
    total = round(net_subtotal + delivery_fee, 2)
    return {
        "items": detailed_items,
        "item_count": len(detailed_items),
        "subtotal": round(subtotal, 2),
        "bulk_discount": round(bulk_discount, 2),
        "delivery_fee": delivery_fee,
        "total": total,
        "middleman_savings": round(middleman_savings, 2),
    }


@order_bp.route("/cart", methods=["GET"])
@login_required(roles=["buyer"])
def get_cart():
    user = get_current_user()
    summary = _compute_cart_summary(get_db(), user["_id"])
    return jsonify(summary)


@order_bp.route("/cart", methods=["POST"])
@login_required(roles=["buyer"])
def add_to_cart():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    fid = parse_object_id(data.get("flower_id") or "")
    try:
        qty = float(data.get("quantity") or 1)
    except ValueError:
        return jsonify({"error": "Invalid quantity"}), 400

    if not fid or qty <= 0:
        return jsonify({"error": "Valid flower ID and positive quantity required"}), 400

    db = get_db()
    flower = db.flowers.find_one({"_id": fid, "active": True})
    if not flower:
        return jsonify({"error": "Flower not available"}), 404
    if flower["stock_qty"] < qty:
        return jsonify({"error": f"Only {flower['stock_qty']} {flower['unit']} available in stock"}), 400

    cart = db.carts.find_one({"user_id": user["_id"]})
    if not cart:
        db.carts.insert_one({
            "user_id": user["_id"],
            "items": [{"flower_id": fid, "quantity": qty}],
            "updated_at": datetime.now(timezone.utc),
        })
    else:
        items = cart.get("items", [])
        found = False
        for item in items:
            if item["flower_id"] == fid:
                new_qty = item["quantity"] + qty
                if new_qty > flower["stock_qty"]:
                    return jsonify({"error": f"Maximum stock is {flower['stock_qty']} {flower['unit']}"}), 400
                item["quantity"] = round(new_qty, 2)
                found = True
                break
        if not found:
            items.append({"flower_id": fid, "quantity": round(qty, 2)})
        db.carts.update_one(
            {"user_id": user["_id"]},
            {"$set": {"items": items, "updated_at": datetime.now(timezone.utc)}},
        )

    summary = _compute_cart_summary(db, user["_id"])
    return jsonify({"message": f"Added {flower['name']} to cart", **summary})


@order_bp.route("/cart/<flower_id>", methods=["PUT"])
@login_required(roles=["buyer"])
def update_cart_item(flower_id):
    user = get_current_user()
    fid = parse_object_id(flower_id)
    if not fid:
        return jsonify({"error": "Invalid flower ID"}), 400

    data = request.get_json(silent=True) or {}
    try:
        qty = float(data.get("quantity") or 0)
    except ValueError:
        return jsonify({"error": "Invalid quantity"}), 400

    db = get_db()
    cart = db.carts.find_one({"user_id": user["_id"]}) or {"items": []}
    items = cart.get("items", [])

    if qty <= 0:
        items = [i for i in items if i["flower_id"] != fid]
    else:
        flower = db.flowers.find_one({"_id": fid})
        if flower and qty > flower["stock_qty"]:
            return jsonify({"error": f"Only {flower['stock_qty']} {flower['unit']} in stock"}), 400
        for i in items:
            if i["flower_id"] == fid:
                i["quantity"] = round(qty, 2)

    db.carts.update_one(
        {"user_id": user["_id"]},
        {"$set": {"items": items, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return jsonify({"message": "Cart updated", **_compute_cart_summary(db, user["_id"])})


@order_bp.route("/cart/<flower_id>", methods=["DELETE"])
@login_required(roles=["buyer"])
def remove_from_cart(flower_id):
    user = get_current_user()
    fid = parse_object_id(flower_id)
    if not fid:
        return jsonify({"error": "Invalid flower ID"}), 400
    db = get_db()
    db.carts.update_one(
        {"user_id": user["_id"]},
        {"$pull": {"items": {"flower_id": fid}}, "$set": {"updated_at": datetime.now(timezone.utc)}},
    )
    return jsonify({"message": "Removed from cart", **_compute_cart_summary(db, user["_id"])})


@order_bp.route("/payment/razorpay/create-order", methods=["POST"])
@login_required(roles=["buyer"])
def create_razorpay_test_order():
    user = get_current_user()
    db = get_db()
    summary = _compute_cart_summary(db, user["_id"])
    if not summary["items"]:
        return jsonify({"error": "Cart is empty"}), 400

    rzp_order_id = f"order_test_{uuid.uuid4().hex[:12]}"
    return jsonify({
        "razorpay_order_id": rzp_order_id,
        "amount_paise": int(round(summary["total"] * 100)),
        "amount": summary["total"],
        "currency": "INR",
        "mode": "test",
        "key_id": "rzp_test_flower_market_demo",
    })


@order_bp.route("/orders", methods=["POST"])
@login_required(roles=["buyer"])
def place_order():
    user = get_current_user()
    db = get_db()
    data = request.get_json(silent=True) or {}

    delivery_address = (data.get("delivery_address") or user.get("address") or "").strip()
    phone = (data.get("phone") or user.get("phone") or "").strip()
    payment_method = (data.get("payment_method") or "cod").strip().lower()
    order_type = (data.get("order_type") or "household").strip()
    notes = (data.get("notes") or "").strip()
    razorpay_payment_id = (data.get("razorpay_payment_id") or "").strip()

    if not delivery_address or not phone:
        return jsonify({"error": "Delivery address and phone number are required"}), 400
    if payment_method not in ("cod", "razorpay_test"):
        return jsonify({"error": "Payment method must be cod or razorpay_test"}), 400
    if payment_method == "razorpay_test" and not razorpay_payment_id:
        return jsonify({"error": "Razorpay test payment confirmation is required"}), 400

    summary = _compute_cart_summary(db, user["_id"])
    if not summary["items"]:
        return jsonify({"error": "Your cart is empty"}), 400

    for item in summary["items"]:
        flower = db.flowers.find_one({"_id": parse_object_id(item["flower_id"])})
        if not flower or flower["stock_qty"] < item["quantity"]:
            return jsonify({"error": f"Insufficient stock for {item['name']}"}), 400

    by_seller = {}
    for item in summary["items"]:
        by_seller.setdefault(item["seller_id"], []).append(item)

    now = datetime.now(timezone.utc)
    created_orders = []

    for sid_str, seller_items in by_seller.items():
        sid = parse_object_id(sid_str)
        seller_subtotal = round(sum(i["line_gross"] for i in seller_items), 2)
        seller_disc = round(sum(i["line_discount"] for i in seller_items), 2)
        net = round(seller_subtotal - seller_disc, 2)
        deliv = 0.0 if net >= 1000 else round(45.0 / len(by_seller), 2)
        total = round(net + deliv, 2)
        farmer_earnings = round(net * 0.95, 2)
        savings = round(
            sum(
                max(0.0, (i["unit_price"] * 1.28 * i["quantity"]) - i["line_total"])
                for i in seller_items
            ),
            2,
        )

        order_num = f"FM-{now.strftime('%Y')}-{uuid.uuid4().hex[:5].upper()}"
        has_bulk = any(i["is_bulk"] for i in seller_items)

        order_doc = {
            "order_number": order_num,
            "buyer_id": user["_id"],
            "buyer_name": user.get("name"),
            "buyer_email": user.get("email"),
            "seller_id": sid,
            "seller_name": seller_items[0]["seller_name"],
            "farm_name": seller_items[0]["farm_name"],
            "items": [
                {
                    "flower_id": parse_object_id(i["flower_id"]),
                    "name": i["name"],
                    "category": i["category"],
                    "unit": i["unit"],
                    "unit_price": round(i["line_total"] / i["quantity"], 2),
                    "quantity": i["quantity"],
                    "is_bulk": i["is_bulk"],
                    "line_total": i["line_total"],
                    "image_url": i["image_url"],
                }
                for i in seller_items
            ],
            "subtotal": seller_subtotal,
            "bulk_discount": seller_disc,
            "delivery_fee": deliv,
            "total": total,
            "farmer_earnings": farmer_earnings,
            "middleman_savings": savings,
            "status": "Pending",
            "payment_method": payment_method,
            "payment_status": "paid" if payment_method == "razorpay_test" else "cod_pending",
            "razorpay_payment_id": razorpay_payment_id if payment_method == "razorpay_test" else "",
            "delivery_address": delivery_address,
            "phone": phone,
            "order_type": "bulk_event" if has_bulk else order_type,
            "notes": notes,
            "status_history": [
                {"status": "Pending", "note": "Order placed by buyer", "timestamp": now.isoformat()}
            ],
            "created_at": now,
            "updated_at": now,
        }
        res = db.orders.insert_one(order_doc)
        order_doc["_id"] = res.inserted_id
        created_orders.append(serialize_doc(order_doc))

        for i in seller_items:
            db.flowers.update_one(
                {"_id": parse_object_id(i["flower_id"])},
                {"$inc": {"stock_qty": -i["quantity"]}},
            )

        create_notification(
            sid,
            f"New Order {order_num}",
            f"{user.get('name')} ordered {len(seller_items)} flower item(s) worth Rs {total}.",
            ntype="order",
        )

    db.carts.update_one({"user_id": user["_id"]}, {"$set": {"items": []}})

    return jsonify({
        "message": f"Placed {len(created_orders)} order(s) successfully!",
        "orders": created_orders,
    }), 201


@order_bp.route("/orders", methods=["GET"])
@login_required()
def list_orders():
    user = get_current_user()
    db = get_db()
    role = user.get("role")
    scope = request.args.get("scope") or ("seller" if role == "seller" else "buyer")
    status = (request.args.get("status") or "").strip()

    if role == "admin" and scope == "all":
        query = {}
    elif role == "seller" or (role == "admin" and scope == "seller"):
        query = {"seller_id": user["_id"]}
    else:
        query = {"buyer_id": user["_id"]}

    if status and status.lower() != "all":
        query["status"] = status

    orders = list(db.orders.find(query).sort("created_at", -1))
    return jsonify({"orders": serialize_doc(orders)})


@order_bp.route("/orders/<order_id>/reorder", methods=["POST"])
@login_required(roles=["buyer"])
def reorder_to_cart(order_id):
    oid = parse_object_id(order_id)
    if not oid:
        return jsonify({"error": "Invalid order ID"}), 400
    user = get_current_user()
    db = get_db()
    order = db.orders.find_one({"_id": oid, "buyer_id": user["_id"]})
    if not order:
        return jsonify({"error": "Order not found"}), 404

    cart = db.carts.find_one({"user_id": user["_id"]}) or {"items": []}
    cart_items = list(cart.get("items", []))
    added_count = 0
    skipped = []

    for it in order.get("items", []):
        fid = it.get("flower_id")
        if not fid:
            continue
        flower = db.flowers.find_one({"_id": fid, "active": True})
        if not flower or float(flower.get("stock_qty", 0)) <= 0:
            skipped.append(it.get("name", "Flower"))
            continue
        desired = float(it.get("quantity") or 1)
        avail = float(flower.get("stock_qty", 0))
        existing = next((c for c in cart_items if c["flower_id"] == fid), None)
        if existing:
            existing["quantity"] = round(min(avail, existing["quantity"] + desired), 2)
        else:
            cart_items.append({"flower_id": fid, "quantity": round(min(avail, desired), 2)})
        added_count += 1

    if added_count == 0:
        return jsonify({"error": "Items from this order are currently out of stock"}), 400

    db.carts.update_one(
        {"user_id": user["_id"]},
        {"$set": {"items": cart_items, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    summary = _compute_cart_summary(db, user["_id"])
    msg = f"Added {added_count} item(s) from {order['order_number']} to your cart"
    if skipped:
        msg += f" (skipped out-of-stock: {', '.join(skipped)})"
    return jsonify({"message": msg, **summary})


@order_bp.route("/wishlist", methods=["GET"])
@login_required(roles=["buyer"])
def get_wishlist():
    user = get_current_user()
    db = get_db()
    doc = db.wishlists.find_one({"user_id": user["_id"]}) or {"flower_ids": []}
    fids = doc.get("flower_ids", [])
    items = []
    if fids:
        from utils.helpers import compute_freshness, estimate_distance_km
        buyer_city = user.get("city") or "Bengaluru"
        for f in db.flowers.find({"_id": {"$in": fids}, "active": True}):
            item = serialize_doc(f)
            item["freshness"] = compute_freshness(item.get("harvest_date", ""), item.get("shelf_life_days", 4))
            item["distance_km"] = estimate_distance_km(buyer_city, item.get("city", ""))
            price = float(item.get("price") or 0)
            ref = float(item.get("market_reference_price") or round(price * 1.28))
            item["middleman_savings"] = max(0, int(round(ref - price)))
            items.append(item)
    return jsonify({"items": items, "wishlist_ids": [str(x) for x in fids], "count": len(items)})


@order_bp.route("/wishlist/toggle", methods=["POST"])
@login_required(roles=["buyer"])
def toggle_wishlist():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    fid = parse_object_id(data.get("flower_id") or "")
    if not fid:
        return jsonify({"error": "Invalid flower ID"}), 400
    db = get_db()
    flower = db.flowers.find_one({"_id": fid})
    if not flower:
        return jsonify({"error": "Flower not found"}), 404

    doc = db.wishlists.find_one({"user_id": user["_id"]}) or {"flower_ids": []}
    fids = list(doc.get("flower_ids", []))
    if fid in fids:
        fids = [x for x in fids if x != fid]
        saved = False
        msg = f"Removed {flower['name']} from Wishlist"
    else:
        fids.append(fid)
        saved = True
        msg = f"Saved {flower['name']} to Wishlist"

    db.wishlists.update_one(
        {"user_id": user["_id"]},
        {"$set": {"flower_ids": fids, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return jsonify({
        "saved": saved,
        "message": msg,
        "wishlist_ids": [str(x) for x in fids],
        "count": len(fids),
    })


@order_bp.route("/wishlist/move-all-to-cart", methods=["POST"])
@login_required(roles=["buyer"])
def move_wishlist_to_cart():
    user = get_current_user()
    db = get_db()
    doc = db.wishlists.find_one({"user_id": user["_id"]}) or {"flower_ids": []}
    fids = doc.get("flower_ids", [])
    if not fids:
        return jsonify({"error": "Your wishlist is empty"}), 400

    cart = db.carts.find_one({"user_id": user["_id"]}) or {"items": []}
    cart_items = list(cart.get("items", []))
    added = 0
    for fid in fids:
        flower = db.flowers.find_one({"_id": fid, "active": True})
        if not flower or float(flower.get("stock_qty", 0)) <= 0:
            continue
        existing = next((c for c in cart_items if c["flower_id"] == fid), None)
        if existing:
            existing["quantity"] = round(min(float(flower["stock_qty"]), existing["quantity"] + 1), 2)
        else:
            cart_items.append({"flower_id": fid, "quantity": 1})
        added += 1

    if added == 0:
        return jsonify({"error": "No wishlisted items are currently in stock"}), 400

    db.carts.update_one(
        {"user_id": user["_id"]},
        {"$set": {"items": cart_items, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    summary = _compute_cart_summary(db, user["_id"])
    return jsonify({"message": f"Added {added} wishlisted flower(s) to cart!", **summary})


@order_bp.route("/orders/<order_id>/status", methods=["PUT"])
@login_required()
def update_order_status(order_id):
    oid = parse_object_id(order_id)
    if not oid:
        return jsonify({"error": "Invalid order ID"}), 400

    db = get_db()
    order = db.orders.find_one({"_id": oid})
    if not order:
        return jsonify({"error": "Order not found"}), 404

    user = get_current_user()
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    note = (data.get("note") or "").strip()

    if new_status not in ALLOWED_STATUSES:
        return jsonify({"error": f"Status must be one of: {', '.join(ALLOWED_STATUSES)}"}), 400

    role = user.get("role")
    is_buyer = order["buyer_id"] == user["_id"]
    is_seller = order["seller_id"] == user["_id"]

    if role != "admin":
        if is_buyer and not is_seller:
            if new_status != "Cancelled" or order["status"] != "Pending":
                return jsonify({"error": "Buyers can only cancel Pending orders"}), 403
        elif is_seller:
            if order["status"] in ("Delivered", "Cancelled"):
                return jsonify({"error": "Completed or cancelled orders cannot be modified"}), 400
        else:
            return jsonify({"error": "Access denied"}), 403

    now = datetime.now(timezone.utc)
    updates = {
        "status": new_status,
        "updated_at": now,
    }
    if new_status == "Delivered" and order.get("payment_method") == "cod":
        updates["payment_status"] = "paid"

    if new_status == "Cancelled" and order["status"] in ("Pending", "Confirmed", "Packed"):
        for item in order.get("items", []):
            if item.get("flower_id"):
                db.flowers.update_one(
                    {"_id": item["flower_id"]},
                    {"$inc": {"stock_qty": item["quantity"]}},
                )

    history_entry = {
        "status": new_status,
        "note": note or f"Order marked as {new_status}",
        "timestamp": now.isoformat(),
    }

    db.orders.update_one(
        {"_id": oid},
        {"$set": updates, "$push": {"status_history": history_entry}},
    )

    if is_buyer and not is_seller:
        create_notification(
            order["seller_id"],
            f"Order {order['order_number']} Cancelled",
            f"Buyer cancelled order {order['order_number']}.",
            ntype="order",
        )
    else:
        create_notification(
            order["buyer_id"],
            f"Order {order['order_number']} is {new_status}",
            f"{order.get('farm_name')} updated your order status to {new_status}.",
            ntype="order",
        )

    updated = db.orders.find_one({"_id": oid})
    return jsonify({"message": f"Order status updated to {new_status}", "order": serialize_doc(updated)})


@order_bp.route("/reviews", methods=["POST"])
@login_required(roles=["buyer"])
def submit_review():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    fid = parse_object_id(data.get("flower_id") or "")
    comment = (data.get("comment") or "").strip()
    try:
        rating = int(data.get("rating") or 5)
    except ValueError:
        return jsonify({"error": "Rating must be 1 to 5"}), 400

    if not fid or not (1 <= rating <= 5) or not comment:
        return jsonify({"error": "Flower ID, rating (1-5), and review comment are required"}), 400

    db = get_db()
    flower = db.flowers.find_one({"_id": fid})
    if not flower:
        return jsonify({"error": "Flower not found"}), 404

    now = datetime.now(timezone.utc)
    review_doc = {
        "flower_id": fid,
        "seller_id": flower["seller_id"],
        "buyer_id": user["_id"],
        "buyer_name": user.get("name"),
        "rating": rating,
        "comment": comment,
        "created_at": now,
    }
    db.reviews.insert_one(review_doc)

    f_reviews = list(db.reviews.find({"flower_id": fid}))
    f_avg = round(sum(r["rating"] for r in f_reviews) / len(f_reviews), 1)
    db.flowers.update_one({"_id": fid}, {"$set": {"rating": f_avg, "review_count": len(f_reviews)}})

    s_reviews = list(db.reviews.find({"seller_id": flower["seller_id"]}))
    s_avg = round(sum(r["rating"] for r in s_reviews) / len(s_reviews), 1)
    db.users.update_one({"_id": flower["seller_id"]}, {"$set": {"rating": s_avg, "review_count": len(s_reviews)}})

    create_notification(
        flower["seller_id"],
        f"New {rating}-Star Review",
        f"{user.get('name')} reviewed {flower['name']}: \"{comment[:60]}\"",
        ntype="review",
    )

    return jsonify({"message": "Thank you for your rating and review!", "rating": f_avg}), 201


@order_bp.route("/notifications", methods=["GET"])
@login_required()
def get_notifications():
    user = get_current_user()
    db = get_db()
    notes = list(db.notifications.find({"user_id": user["_id"]}).sort("created_at", -1).limit(20))
    unread = sum(1 for n in notes if not n.get("read"))
    return jsonify({"notifications": serialize_doc(notes), "unread_count": unread})


@order_bp.route("/notifications/read", methods=["POST"])
@login_required()
def mark_notifications_read():
    user = get_current_user()
    db = get_db()
    db.notifications.update_many({"user_id": user["_id"], "read": False}, {"$set": {"read": True}})
    return jsonify({"message": "All notifications marked as read"})


@order_bp.route("/complaints", methods=["GET", "POST"])
def handle_complaints():
    db = get_db()
    user = get_current_user()

    if request.method == "GET":
        if not user:
            return jsonify({"complaints": []})
        q = {} if user.get("role") == "admin" else {"user_id": user["_id"]}
        rows = list(db.complaints.find(q).sort("created_at", -1))
        return jsonify({"complaints": serialize_doc(rows)})

    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "").strip()
    message = (data.get("message") or "").strip()
    order_number = (data.get("order_number") or "").strip()
    name = (data.get("name") or (user.get("name") if user else "")).strip()
    email = (data.get("email") or (user.get("email") if user else "")).strip()

    if not subject or not message or not name or not email:
        return jsonify({"error": "Name, email, subject, and message are required"}), 400

    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user["_id"] if user else None,
        "user_name": name,
        "user_email": email,
        "order_number": order_number,
        "subject": subject,
        "message": message,
        "status": "Open",
        "admin_reply": "",
        "created_at": now,
        "updated_at": now,
    }
    res = db.complaints.insert_one(doc)
    doc["_id"] = res.inserted_id
    return jsonify({"message": "Your message / complaint has been submitted to Admin support.", "complaint": serialize_doc(doc)}), 201
