from flask import Blueprint, render_template, redirect, url_for, request
from db import get_db
from services.auth_service import get_current_user, login_required, role_home_endpoint
from services.demand_predictor import predict_flower_demand
from utils.helpers import compute_freshness, estimate_distance_km, parse_object_id, serialize_doc

pages_bp = Blueprint("pages", __name__)


def _base_context():
    db = get_db()
    user = get_current_user()
    categories = serialize_doc(list(db.categories.find({"active": True}).sort("name", 1)))
    cart_count = 0
    wishlist_ids = []
    unread_notifications = 0
    pending_seller_orders = 0

    if user:
        if user.get("role") == "buyer":
            cart = db.carts.find_one({"user_id": user["_id"]})
            if cart:
                cart_count = len(cart.get("items", []))
            wdoc = db.wishlists.find_one({"user_id": user["_id"]})
            if wdoc:
                wishlist_ids = [str(x) for x in wdoc.get("flower_ids", [])]
        elif user.get("role") == "seller":
            pending_seller_orders = db.orders.count_documents({"seller_id": user["_id"], "status": "Pending"})
        unread_notifications = db.notifications.count_documents({"user_id": user["_id"], "read": False})

    safe_user = serialize_doc(user)
    if safe_user:
        safe_user.pop("password_hash", None)
    return {
        "current_user": safe_user,
        "nav_categories": categories,
        "cart_count": cart_count,
        "wishlist_ids": wishlist_ids,
        "wishlist_count": len(wishlist_ids),
        "unread_notifications": unread_notifications,
        "pending_seller_orders": pending_seller_orders,
    }


def _redirect_if_non_buyer(ctx):
    user = ctx.get("current_user")
    if user and user.get("role") != "buyer":
        return redirect(url_for(role_home_endpoint(user)))
    return None


@pages_bp.route("/")
def home():
    ctx = _base_context()
    if not ctx["current_user"]:
        return redirect(url_for("pages.auth_page"))
    redir = _redirect_if_non_buyer(ctx)
    if redir:
        return redir

    db = get_db()
    buyer_city = ctx["current_user"].get("city") or "Bengaluru"

    raw_featured = list(db.flowers.find({"active": True, "stock_qty": {"$gt": 0}}).sort([("featured", -1), ("_id", -1)]).limit(12))
    featured = []
    for f in raw_featured:
        item = serialize_doc(f)
        item["freshness"] = compute_freshness(item.get("harvest_date", ""), item.get("shelf_life_days", 4))
        item["distance_km"] = estimate_distance_km(buyer_city, item.get("city", ""))
        featured.append(item)

    rose_docs = serialize_doc(list(db.flowers.find({"category": "Rose", "active": True, "stock_qty": {"$gt": 0}})))
    rose_by_color = {}
    for r in rose_docs:
        col = r.get("color", "")
        if col and col not in rose_by_color:
            rose_by_color[col] = r

    market_rates = serialize_doc(list(db.market_prices.find({}).limit(6)))
    demand_preview = predict_flower_demand(occasion="wedding")["predictions"][:4]
    sellers = serialize_doc(list(db.users.find({"role": "seller", "verified": True, "active": True}, {"password_hash": 0}).limit(4)))
    for s in sellers:
        s["distance_km"] = estimate_distance_km(buyer_city, s.get("city", ""))

    buyer_oid = parse_object_id(ctx["current_user"]["_id"])
    buyer_orders = list(db.orders.find({"buyer_id": buyer_oid})) if buyer_oid else []
    buyer_savings = int(round(sum(float(o.get("middleman_savings", 0)) for o in buyer_orders if o.get("status") != "Cancelled")))
    active_orders = sum(1 for o in buyer_orders if o.get("status") in ("Pending", "Confirmed", "Packed", "Shipped"))

    ctx.update({
        "featured_flowers": featured,
        "rose_variants": list(rose_by_color.values()),
        "total_flowers_count": db.flowers.count_documents({"active": True, "stock_qty": {"$gt": 0}}),
        "total_categories_count": db.categories.count_documents({"active": True}),
        "market_rates": market_rates,
        "demand_preview": demand_preview,
        "nearby_sellers": sellers,
        "buyer_stats": {
            "total_orders": len(buyer_orders),
            "active_orders": active_orders,
            "total_savings": buyer_savings,
        },
    })
    return render_template("index.html", **ctx)


# ---------- SEPARATE PORTAL AUTH ROUTES ----------

@pages_bp.route("/login")
def auth_page():
    ctx = _base_context()
    if ctx["current_user"]:
        return redirect(url_for(role_home_endpoint(ctx["current_user"])))
    return render_template("auth_portal.html", **ctx)


@pages_bp.route("/auth")
def auth_alias():
    return auth_page()


@pages_bp.route("/register")
def register_page():
    ctx = _base_context()
    if ctx["current_user"]:
        return redirect(url_for(role_home_endpoint(ctx["current_user"])))
    return render_template("auth_portal.html", **ctx)


@pages_bp.route("/buyer/login")
def buyer_login_page():
    ctx = _base_context()
    if ctx["current_user"]:
        return redirect(url_for(role_home_endpoint(ctx["current_user"])))
    ctx["initial_mode"] = "login"
    return render_template("buyer_auth.html", **ctx)


@pages_bp.route("/buyer/register")
def buyer_register_page():
    ctx = _base_context()
    if ctx["current_user"]:
        return redirect(url_for(role_home_endpoint(ctx["current_user"])))
    ctx["initial_mode"] = "register"
    return render_template("buyer_auth.html", **ctx)


@pages_bp.route("/seller/login")
def seller_login_page():
    ctx = _base_context()
    if ctx["current_user"]:
        return redirect(url_for(role_home_endpoint(ctx["current_user"])))
    ctx["initial_mode"] = "login"
    return render_template("seller_auth.html", **ctx)


@pages_bp.route("/seller/register")
def seller_register_page():
    ctx = _base_context()
    if ctx["current_user"]:
        return redirect(url_for(role_home_endpoint(ctx["current_user"])))
    ctx["initial_mode"] = "register"
    return render_template("seller_auth.html", **ctx)


@pages_bp.route("/admin/login")
def admin_login_page():
    ctx = _base_context()
    if ctx["current_user"]:
        return redirect(url_for(role_home_endpoint(ctx["current_user"])))
    return render_template("admin_auth.html", **ctx)


@pages_bp.route("/profile")
@login_required()
def profile_page():
    ctx = _base_context()
    return render_template("profile.html", **ctx)


# ---------- BUYER ROUTES ----------

@pages_bp.route("/shop")
def shop():
    ctx = _base_context()
    redir = _redirect_if_non_buyer(ctx)
    if redir:
        return redir
    db = get_db()
    cities = sorted({c for c in db.flowers.distinct("city") if c})
    colors = sorted({c for c in db.flowers.distinct("color") if c})
    ctx["cities"] = cities
    ctx["colors"] = colors
    ctx["initial_category"] = request.args.get("category", "all")
    ctx["initial_color"] = request.args.get("color", "all")
    ctx["initial_q"] = request.args.get("q", "")
    ctx["initial_city"] = request.args.get("city", "all")
    return render_template("shop.html", **ctx)


@pages_bp.route("/categories")
def categories_page():
    ctx = _base_context()
    redir = _redirect_if_non_buyer(ctx)
    if redir:
        return redir
    db = get_db()
    cats = ctx["nav_categories"]
    for c in cats:
        c["listing_count"] = db.flowers.count_documents({"category": c["name"], "active": True, "stock_qty": {"$gt": 0}})
        low = db.flowers.find_one({"category": c["name"], "active": True, "stock_qty": {"$gt": 0}}, sort=[("price", 1)])
        c["starting_price"] = low["price"] if low else None
        c["starting_unit"] = low["unit"] if low else "kg"
    ctx["categories_detailed"] = cats
    return render_template("categories.html", **ctx)


@pages_bp.route("/product/<flower_id>")
def product_detail(flower_id):
    ctx = _base_context()
    redir = _redirect_if_non_buyer(ctx)
    if redir:
        return redir
    oid = parse_object_id(flower_id)
    if not oid:
        return redirect(url_for("pages.shop"))
    db = get_db()
    doc = db.flowers.find_one({"_id": oid})
    if not doc:
        return redirect(url_for("pages.shop"))

    buyer_city = (ctx["current_user"] or {}).get("city") or "Bengaluru"
    flower = serialize_doc(doc)
    flower["freshness"] = compute_freshness(flower.get("harvest_date", ""), flower.get("shelf_life_days", 4))
    flower["distance_km"] = estimate_distance_km(buyer_city, flower.get("city", ""))
    ref = float(flower.get("market_reference_price") or round(flower["price"] * 1.28))
    flower["middleman_savings"] = max(0, int(round(ref - flower["price"])))

    comps = list(db.flowers.find({"category": doc["category"], "active": True, "stock_qty": {"$gt": 0}}).sort("price", 1))
    comparisons = []
    for c in comps:
        item = serialize_doc(c)
        item["freshness"] = compute_freshness(item.get("harvest_date", ""), item.get("shelf_life_days", 4))
        item["distance_km"] = estimate_distance_km(buyer_city, item.get("city", ""))
        comparisons.append(item)

    reviews = serialize_doc(list(db.reviews.find({"flower_id": oid}).sort("created_at", -1)))
    ctx.update({"flower": flower, "comparisons": comparisons, "reviews": reviews})
    return render_template("product_detail.html", **ctx)


@pages_bp.route("/farm/<seller_id>")
def farm_storefront(seller_id):
    ctx = _base_context()
    redir = _redirect_if_non_buyer(ctx)
    if redir:
        return redir
    oid = parse_object_id(seller_id)
    if not oid:
        return redirect(url_for("pages.shop"))
    db = get_db()
    seller = db.users.find_one({"_id": oid, "role": "seller", "active": True}, {"password_hash": 0, "reset_code": 0})
    if not seller:
        return redirect(url_for("pages.shop"))

    buyer_city = (ctx["current_user"] or {}).get("city") or "Bengaluru"
    farm = serialize_doc(seller)
    farm["distance_km"] = estimate_distance_km(buyer_city, farm.get("city", ""))

    raw_flowers = list(db.flowers.find({"seller_id": oid, "active": True, "stock_qty": {"$gt": 0}}).sort("featured", -1))
    flowers = []
    for f in raw_flowers:
        item = serialize_doc(f)
        item["freshness"] = compute_freshness(item.get("harvest_date", ""), item.get("shelf_life_days", 4))
        item["distance_km"] = farm["distance_km"]
        ref = float(item.get("market_reference_price") or round(item["price"] * 1.28))
        item["middleman_savings"] = max(0, int(round(ref - item["price"])))
        flowers.append(item)

    reviews = serialize_doc(list(db.reviews.find({"seller_id": oid}).sort("created_at", -1).limit(12)))
    ctx.update({"farm": farm, "farm_flowers": flowers, "farm_reviews": reviews})
    return render_template("farm_storefront.html", **ctx)


@pages_bp.route("/compare")
def compare_page():
    ctx = _base_context()
    redir = _redirect_if_non_buyer(ctx)
    if redir:
        return redir
    ctx["initial_category"] = request.args.get("category", "Rose")
    return render_template("compare.html", **ctx)


@pages_bp.route("/wishlist")
@login_required(roles=["buyer"])
def wishlist_page():
    ctx = _base_context()
    return render_template("wishlist.html", **ctx)


@pages_bp.route("/market-prices")
def market_prices_page():
    ctx = _base_context()
    if ctx["current_user"] and ctx["current_user"].get("role") == "seller":
        return redirect(url_for("pages.seller_insights"))
    return render_template("market_prices.html", **ctx)


@pages_bp.route("/demand-prediction")
def demand_prediction_page():
    ctx = _base_context()
    if ctx["current_user"] and ctx["current_user"].get("role") == "seller":
        return redirect(url_for("pages.seller_insights"))
    return render_template("demand_prediction.html", **ctx)


@pages_bp.route("/cart")
@login_required(roles=["buyer"])
def cart_page():
    ctx = _base_context()
    return render_template("cart.html", **ctx)


@pages_bp.route("/checkout")
@login_required(roles=["buyer"])
def checkout_page():
    ctx = _base_context()
    return render_template("checkout.html", **ctx)


@pages_bp.route("/orders")
@login_required(roles=["buyer"])
def orders_page():
    ctx = _base_context()
    return render_template("orders.html", **ctx)


# ---------- DEDICATED SELLER PORTAL ROUTES ----------

@pages_bp.route("/sell")
@pages_bp.route("/seller")
@login_required(roles=["seller", "admin"])
def seller_dashboard():
    ctx = _base_context()
    return render_template("seller_dashboard.html", **ctx)


@pages_bp.route("/seller/inventory")
@login_required(roles=["seller", "admin"])
def seller_inventory():
    ctx = _base_context()
    return render_template("seller_inventory.html", **ctx)


@pages_bp.route("/seller/orders")
@login_required(roles=["seller", "admin"])
def seller_orders():
    ctx = _base_context()
    return render_template("seller_orders.html", **ctx)


@pages_bp.route("/seller/reviews")
@login_required(roles=["seller", "admin"])
def seller_reviews_page():
    ctx = _base_context()
    return render_template("seller_reviews.html", **ctx)


@pages_bp.route("/seller/insights")
@login_required(roles=["seller", "admin"])
def seller_insights():
    ctx = _base_context()
    return render_template("seller_insights.html", **ctx)


# ---------- ADMIN ROUTES ----------

@pages_bp.route("/admin")
@login_required(roles=["admin"])
def admin_dashboard():
    ctx = _base_context()
    return render_template("admin_dashboard.html", **ctx)


@pages_bp.route("/contact")
def contact_page():
    ctx = _base_context()
    return render_template("contact.html", **ctx)
