from datetime import datetime, timedelta, timezone
from pymongo import MongoClient, ASCENDING, DESCENDING
from werkzeug.security import generate_password_hash
from config import Config


_client = None
_db = None


def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=5000)
        _db = _client[Config.MONGO_DB_NAME]
        _ensure_indexes(_db)
        seed_database(_db)
    return _db


def _ensure_indexes(db):
    existing_idx = db.users.index_information()
    if "email_1" in existing_idx and not existing_idx["email_1"].get("sparse"):
        db.users.drop_index("email_1")
    db.users.create_index([("email", ASCENDING)], unique=True, sparse=True)
    db.users.create_index([("phone", ASCENDING)], unique=True, sparse=True)
    db.otp_codes.create_index([("phone", ASCENDING)])
    db.categories.create_index([("name", ASCENDING)], unique=True)
    db.flowers.create_index([("category", ASCENDING), ("active", ASCENDING)])
    db.flowers.create_index([("seller_id", ASCENDING)])
    db.orders.create_index([("buyer_id", ASCENDING), ("created_at", DESCENDING)])
    db.orders.create_index([("seller_id", ASCENDING), ("created_at", DESCENDING)])
    db.reviews.create_index([("flower_id", ASCENDING)])
    db.notifications.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])


DEFAULT_CATEGORIES = [
    {
        "name": "Rose",
        "slug": "rose",
        "local_name": "Gulabi",
        "season": "Year-round (Peak: Nov–Feb)",
        "description": "Red Dutch, Pink Paneer, Yellow Button, and White Bridal roses fresh from polyhouses and open farms.",
        "image_url": "/static/images/flowers/red-rose.png",
        "active": True,
    },
    {
        "name": "Jasmine (Mallige)",
        "slug": "jasmine",
        "local_name": "Mysore Mallige / Gundu Mallige",
        "season": "Mar–Oct (Peak Summer & Festivals)",
        "description": "Hand-picked snowy white morning jasmine buds prized for garlands, pooja, and bridal adornment.",
        "image_url": "/static/images/flowers/white-jasmine.png",
        "active": True,
    },
    {
        "name": "Marigold (Chendu Hoovu)",
        "slug": "marigold",
        "local_name": "Chendu Hoovu / Genda",
        "season": "Year-round (Peak: Aug–Jan)",
        "description": "Vibrant saffron-orange and golden-yellow marigolds ideal for mandaps, temples, and torans.",
        "image_url": "/static/images/flowers/orange-marigold.png",
        "active": True,
    },
    {
        "name": "Chrysanthemum (Chamanthi)",
        "slug": "chrysanthemum",
        "local_name": "Chamanthi / Sevige Hoovu",
        "season": "Sep–Feb",
        "description": "Long-lasting white, golden-yellow, and purple chamanthi blooms used in temple garlands and floral decor.",
        "image_url": "/static/images/flowers/yellow-chrysanthemum.png",
        "active": True,
    },
    {
        "name": "Lotus",
        "slug": "lotus",
        "local_name": "Tavare / Kamala",
        "season": "Jun–Nov",
        "description": "Sacred pink and white pond-harvested lotuses for pooja rituals and ceremonial offerings.",
        "image_url": "/static/images/flowers/pink-lotus.png",
        "active": True,
    },
    {
        "name": "Lily",
        "slug": "lily",
        "local_name": "Asiatic & Oriental Lily",
        "season": "Oct–Apr",
        "description": "Graceful pink, white, and orange scented lily stems for bouquets, stage arrangements, and gifting.",
        "image_url": "/static/images/flowers/pink-lily.png",
        "active": True,
    },
    {
        "name": "Sunflower",
        "slug": "sunflower",
        "local_name": "Suryakanti",
        "season": "Year-round",
        "description": "Bright golden-yellow farm sunflowers bringing warmth to events and home vases.",
        "image_url": "/static/images/flowers/yellow-sunflower.png",
        "active": True,
    },
    {
        "name": "Kanakambara",
        "slug": "kanakambara",
        "local_name": "Kanakambaram",
        "season": "Feb–Sep",
        "description": "Delicate coral-orange flowers woven into traditional South Indian hair strings and venis.",
        "image_url": "/static/images/flowers/orange-kanakambara.png",
        "active": True,
    },
    {
        "name": "Gerbera",
        "slug": "gerbera",
        "local_name": "Gerbera Daisy",
        "season": "Year-round (Polyhouse)",
        "description": "Crisp pink, crimson red, and sunny yellow greenhouse gerberas for wedding stages and centerpieces.",
        "image_url": "/static/images/flowers/pink-gerbera.png",
        "active": True,
    },
    {
        "name": "Crossandra",
        "slug": "crossandra",
        "local_name": "Aboli / Firecracker Flower",
        "season": "Jan–Oct",
        "description": "Vibrant apricot-orange and yellow crossandra blooms harvested fresh at dawn for daily strings.",
        "image_url": "/static/images/flowers/orange-crossandra.png",
        "active": True,
    },
    {
        "name": "Orchid",
        "slug": "orchid",
        "local_name": "Phalaenopsis & Vanda",
        "season": "Year-round (Greenhouse)",
        "description": "Exotic purple and pure-white arching orchid stems grown in climate-controlled polyhouses.",
        "image_url": "/static/images/flowers/purple-orchid.png",
        "active": True,
    },
    {
        "name": "Tulip",
        "slug": "tulip",
        "local_name": "Dutch Garden Tulip",
        "season": "Nov–Mar",
        "description": "Velvety crimson-red and sunlit golden-yellow Dutch tulips chilled at farm level for long vase life.",
        "image_url": "/static/images/flowers/red-tulip.png",
        "active": True,
    },
    {
        "name": "Tuberose (Rajnigandha)",
        "slug": "tuberose",
        "local_name": "Sugandharaja / Rajanigandha",
        "season": "Year-round (Peak: Apr–Nov)",
        "description": "Intensely fragrant snowy-white starry tuberose spikes favored for jaimala garlands and bouquets.",
        "image_url": "/static/images/flowers/white-tuberose.png",
        "active": True,
    },
    {
        "name": "Hibiscus (Dasavala)",
        "slug": "hibiscus",
        "local_name": "Dasavala / Semparuthi",
        "season": "Year-round",
        "description": "Fresh morning-picked crimson-red hibiscus blossoms sacred for Ganesha & Devi pooja rituals.",
        "image_url": "/static/images/flowers/red-hibiscus.png",
        "active": True,
    },
    {
        "name": "Carnation",
        "slug": "carnation",
        "local_name": "Frilled Dianthus",
        "season": "Year-round (Polyhouse)",
        "description": "Ruffled pastel-pink carnations with 10+ days of vase life for bridal decor and floral arrangements.",
        "image_url": "/static/images/flowers/pink-carnation.png",
        "active": True,
    },
]


def _sync_missing_catalog(db, seller_lookup, now, today_str, yesterday_str):
    """Idempotently add newly introduced categories, flowers, mandi rates & ML sales history onto existing DBs."""
    for cat in DEFAULT_CATEGORIES:
        if db.categories.count_documents({"name": cat["name"]}) == 0:
            db.categories.insert_one(dict(cat, created_at=now))

    # Build seller ID lookup by email when called on an already-seeded DB
    if not seller_lookup:
        email_map = {
            u["email"]: u
            for u in db.users.find({"role": "seller"})
        }
        ramesh = email_map.get("ramesh@greenvalleyfarm.in")
        lakshmi = email_map.get("lakshmi@malligegrove.in")
        anand = email_map.get("anand@sunbloomfarms.in")
        kavitha = email_map.get("kavitha@petalharvest.in")
        if not (ramesh and lakshmi and anand and kavitha):
            return
        s_ramesh, s_lakshmi, s_anand, s_kavitha = ramesh["_id"], lakshmi["_id"], anand["_id"], kavitha["_id"]
        seller_lookup = {
            s_ramesh: ("Ramesh Gowda", "Green Valley Flower Farm", "Devanahalli", "562110", True, 4.8),
            s_lakshmi: ("Lakshmi Narayana", "Lakshmi Mallige Grove", "Mysuru", "570001", True, 4.9),
            s_anand: ("Anand Reddy", "Anand Sunbloom Farms", "Hosur", "635109", True, 4.6),
            s_kavitha: ("Kavitha Rao", "Kavitha Petal Harvest", "Doddaballapur", "561203", False, 4.5),
        }
    else:
        keys = list(seller_lookup.keys())
        s_ramesh, s_lakshmi, s_anand, s_kavitha = keys[0], keys[1], keys[2], keys[3]

    extra_specs = [
        (s_ramesh, "Peach Juliet Garden Rose", "Rose", "Peach", "English Ruffled Cut", 195, "bundle", 70, "Grade A+ Morning Harvest", today_str, 5, "Year-round", True, 8, 14, "/static/images/flowers/peach-rose.png", True, "Soft champagne-peach garden roses prized for pastel bridal bouquets."),
        (s_anand, "Purple Phalaenopsis Orchid", "Orchid", "Purple", "5-Bloom Arching Stem", 340, "bundle", 55, "Grade A+ Polyhouse", today_str, 12, "Year-round", True, 6, 12, "/static/images/flowers/purple-orchid.png", True, "Velvety deep-purple Phalaenopsis orchid stems grown in Hosur greenhouses."),
        (s_lakshmi, "White Bridal Orchid", "Orchid", "White", "Snowy Bridal Arch", 360, "bundle", 45, "Grade A+ Morning Harvest", today_str, 12, "Year-round", True, 6, 12, "/static/images/flowers/white-orchid.png", True, "Crisp pure-white bridal orchid stems for luxury floral installations."),
        (s_ramesh, "Crimson Red Dutch Tulip", "Tulip", "Red", "Chilled 10-Stem Bunch", 390, "bundle", 40, "Grade A+ Cold Chain", today_str, 7, "Nov-Mar", True, 6, 10, "/static/images/flowers/red-tulip.png", True, "Chilled velvety red tulips with morning dewdrops direct from polyhouse."),
        (s_anand, "Golden Yellow Dutch Tulip", "Tulip", "Yellow", "Sunlit 10-Stem Bunch", 375, "bundle", 42, "Grade A+ Cold Chain", today_str, 7, "Nov-Mar", True, 6, 10, "/static/images/flowers/yellow-tulip.png", False, "Luminous golden-yellow Dutch tulips suited for spring & festive gifting."),
        (s_lakshmi, "White Rajnigandha (Tuberose)", "Tuberose (Rajnigandha)", "White", "Fragrant Long Spike", 260, "kg", 85, "Grade A+ Dawn Harvest", today_str, 4, "Year-round", True, 10, 15, "/static/images/flowers/white-tuberose.png", True, "Intensely fragrant snowy-white tuberose spikes ideal for wedding garlands."),
        (s_kavitha, "White Rajnigandha (Tuberose)", "Tuberose (Rajnigandha)", "White", "Single Garland Bud", 240, "kg", 95, "Grade A Farm Fresh", yesterday_str, 4, "Year-round", True, 10, 14, "/static/images/flowers/white-tuberose.png", False, "Clean dawn-picked tuberose buds directly from Doddaballapur fields."),
        (s_lakshmi, "Crimson Red Hibiscus (Dasavala)", "Hibiscus (Dasavala)", "Red", "Pooja Single Petal", 45, "bundle", 140, "Grade A+ Dawn Harvest", today_str, 2, "Year-round", True, 12, 12, "/static/images/flowers/red-hibiscus.png", True, "Fresh crimson-red five-petal Dasavala blooms harvested at 5 AM for pooja."),
        (s_ramesh, "Pink Frilled Carnation", "Carnation", "Pink", "Pastel Ruffles 20-Stem", 190, "bundle", 110, "Grade A+ Polyhouse", today_str, 10, "Year-round", True, 10, 15, "/static/images/flowers/pink-carnation.png", True, "Long-lasting pastel pink ruffled carnations perfect for table centerpieces."),
        (s_anand, "Pink Frilled Carnation", "Carnation", "Pink", "Hosur Standard 20-Stem", 175, "bundle", 125, "Grade A Polyhouse", today_str, 10, "Year-round", True, 10, 15, "/static/images/flowers/pink-carnation.png", False, "Vibrant pastel-pink carnation stems graded uniformly for event florists."),
    ]

    for spec in extra_specs:
        sid, name, cat, color, variety, price, unit, stock, grade, hdate, shelf, season, bulk_ok, min_bulk, bulk_disc, img, feat, desc = spec
        sname, farm, city, pin, s_ver, s_rat = seller_lookup[sid]
        if db.flowers.count_documents({"name": name, "color": color, "farm_name": farm}) == 0:
            db.flowers.insert_one({
                "seller_id": sid,
                "seller_name": sname,
                "farm_name": farm,
                "seller_verified": s_ver,
                "city": city,
                "pincode": pin,
                "name": name,
                "category": cat,
                "color": color,
                "variety": variety,
                "price": price,
                "market_reference_price": int(round(price * 1.28)),
                "unit": unit,
                "stock_qty": stock,
                "freshness_grade": grade,
                "harvest_date": hdate,
                "shelf_life_days": shelf,
                "seasonal_availability": season,
                "bulk_available": bulk_ok,
                "min_bulk_qty": min_bulk,
                "bulk_discount_pct": bulk_disc,
                "image_url": img,
                "featured": feat,
                "active": True,
                "rating": s_rat,
                "review_count": 4,
                "description": desc,
                "created_at": now,
                "updated_at": now,
            })

    extra_rates = [
        ("Orchid", "Bengaluru KR Market", 310, 355, 420, 340, "bundle"),
        ("Tulip", "Pune Floriculture Market", 340, 395, 450, 380, "bundle"),
        ("Tuberose (Rajnigandha)", "Mysuru Mandi", 220, 275, 340, 255, "kg"),
        ("Hibiscus (Dasavala)", "Bengaluru KR Market", 35, 48, 65, 44, "bundle"),
        ("Carnation", "Hosur Flower Hub", 160, 195, 240, 185, "bundle"),
    ]
    for cat, market, mn, md, mx, prev, unit in extra_rates:
        if db.market_prices.count_documents({"category": cat, "market_name": market}) == 0:
            db.market_prices.insert_one({
                "category": cat,
                "market_name": market,
                "min_price": mn,
                "modal_price": md,
                "max_price": mx,
                "prev_modal_price": prev,
                "change_pct": round(((md - prev) / prev) * 100, 1),
                "unit": unit,
                "date": today_str,
                "updated_at": now,
            })

    extra_cat_base = {
        "Orchid": (240, [1.15, 1.35, 1.05, 1.0, 1.1, 0.95, 0.95, 1.1, 1.25, 1.4, 1.55, 1.5]),
        "Tulip": (190, [1.3, 1.6, 1.25, 0.9, 0.8, 0.75, 0.8, 0.9, 1.0, 1.15, 1.4, 1.5]),
        "Tuberose (Rajnigandha)": (520, [1.0, 1.15, 1.1, 1.25, 1.35, 1.2, 1.15, 1.4, 1.5, 1.65, 1.55, 1.2]),
        "Hibiscus (Dasavala)": (410, [1.05, 1.0, 1.05, 1.15, 1.1, 1.0, 1.05, 1.35, 1.5, 1.6, 1.25, 1.1]),
        "Carnation": (340, [1.15, 1.45, 1.05, 1.0, 1.1, 0.95, 0.95, 1.1, 1.25, 1.35, 1.5, 1.45]),
    }
    festival_months = {1: 1, 2: 1, 4: 1, 8: 1, 9: 1, 10: 1, 11: 1, 12: 1}
    wedding_months = {1: 1, 2: 1, 4: 1, 5: 1, 11: 1, 12: 1}
    for cat, (base_qty, mults) in extra_cat_base.items():
        if db.historical_sales.count_documents({"category": cat}) == 0:
            hist_docs = []
            for m_idx, mult in enumerate(mults, start=1):
                hist_docs.append({
                    "category": cat,
                    "month": m_idx,
                    "festival_flag": festival_months.get(m_idx, 0),
                    "wedding_season": wedding_months.get(m_idx, 0),
                    "avg_temp_c": 22 + (m_idx % 6) * 2,
                    "units_sold": int(round(base_qty * mult)),
                })
            db.historical_sales.insert_many(hist_docs)


def seed_database(db):
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    yesterday_str = (now - timedelta(days=1)).strftime("%Y-%m-%d")

    # If migrating from an older seed without color-matched images, reset catalog collections cleanly
    needs_upgrade = (
        db.users.count_documents({}) > 0
        and db.flowers.count_documents({"color": {"$exists": True}}) == 0
    )
    if needs_upgrade:
        for col in ("users", "categories", "flowers", "market_prices", "historical_sales", "orders", "reviews", "complaints", "notifications", "carts"):
            db[col].delete_many({})
    elif db.users.count_documents({}) > 0:
        _sync_missing_catalog(db, None, now, today_str, yesterday_str)
        return

    db.categories.insert_many([dict(c, created_at=now) for c in DEFAULT_CATEGORIES])

    users_data = [
        {
            "name": "Platform Admin",
            "email": "admin@flowermarket.in",
            "password_hash": generate_password_hash("admin123"),
            "role": "admin",
            "phone": "9800000001",
            "city": "Bengaluru",
            "pincode": "560001",
            "address": "KR Market Agri Hub, Bengaluru",
            "verified": True,
            "active": True,
            "created_at": now,
        },
        {
            "name": "Ramesh Gowda",
            "email": "ramesh@greenvalleyfarm.in",
            "password_hash": generate_password_hash("seller123"),
            "role": "seller",
            "farm_name": "Green Valley Flower Farm",
            "phone": "9845011223",
            "city": "Devanahalli",
            "pincode": "562110",
            "address": "Plot 14, Sadahalli Gate, Devanahalli",
            "verified": True,
            "active": True,
            "rating": 4.8,
            "review_count": 42,
            "created_at": now,
        },
        {
            "name": "Lakshmi Narayana",
            "email": "lakshmi@malligegrove.in",
            "password_hash": generate_password_hash("seller123"),
            "role": "seller",
            "farm_name": "Lakshmi Mallige Grove",
            "phone": "9845122334",
            "city": "Mysuru",
            "pincode": "570001",
            "address": "Hinkal Ring Road, Mysuru",
            "verified": True,
            "active": True,
            "rating": 4.9,
            "review_count": 58,
            "created_at": now,
        },
        {
            "name": "Anand Reddy",
            "email": "anand@sunbloomfarms.in",
            "password_hash": generate_password_hash("seller123"),
            "role": "seller",
            "farm_name": "Anand Sunbloom Farms",
            "phone": "9845233445",
            "city": "Hosur",
            "pincode": "635109",
            "address": "Bagalur Road, Hosur",
            "verified": True,
            "active": True,
            "rating": 4.6,
            "review_count": 31,
            "created_at": now,
        },
        {
            "name": "Kavitha Rao",
            "email": "kavitha@petalharvest.in",
            "password_hash": generate_password_hash("seller123"),
            "role": "seller",
            "farm_name": "Kavitha Petal Harvest",
            "phone": "9845344556",
            "city": "Doddaballapur",
            "pincode": "561203",
            "address": "Rajanukunte Farm Cluster, Doddaballapur",
            "verified": False,
            "active": True,
            "rating": 4.5,
            "review_count": 9,
            "created_at": now,
        },
        {
            "name": "Priya Sharma",
            "email": "priya@buyer.in",
            "password_hash": generate_password_hash("buyer123"),
            "role": "buyer",
            "phone": "9900112233",
            "city": "Bengaluru",
            "pincode": "560034",
            "address": "12th Main, Indiranagar, Bengaluru",
            "verified": True,
            "active": True,
            "created_at": now,
        },
        {
            "name": "Kalyani Mandapa Events",
            "email": "events@kalyanimandapa.in",
            "password_hash": generate_password_hash("buyer123"),
            "role": "buyer",
            "phone": "9900223344",
            "city": "Bengaluru",
            "pincode": "560004",
            "address": "Basavanagudi Wedding Hall, Bengaluru",
            "verified": True,
            "active": True,
            "created_at": now,
        },
    ]
    user_result = db.users.insert_many(users_data)
    ids = user_result.inserted_ids
    admin_id, s_ramesh, s_lakshmi, s_anand, s_kavitha, b_priya, b_kalyani = ids

    seller_lookup = {
        s_ramesh: ("Ramesh Gowda", "Green Valley Flower Farm", "Devanahalli", "562110", True, 4.8),
        s_lakshmi: ("Lakshmi Narayana", "Lakshmi Mallige Grove", "Mysuru", "570001", True, 4.9),
        s_anand: ("Anand Reddy", "Anand Sunbloom Farms", "Hosur", "635109", True, 4.6),
        s_kavitha: ("Kavitha Rao", "Kavitha Petal Harvest", "Doddaballapur", "561203", False, 4.5),
    }

    # Color-matched catalog: flower name, color, and exact matching real photo
    sample_specs = [
        # Roses (Red, Pink, Yellow, White)
        (s_ramesh, "Red Dutch Rose", "Rose", "Red", "Long-stem Grade A+", 160, "bundle", 120, "Grade A+ Morning Harvest", today_str, 5, "Year-round", True, 10, 15, "/static/images/flowers/red-rose.png", True, "Velvet crimson red polyhouse roses cut at 5 AM with crisp foliage."),
        (s_anand, "Red Dutch Rose", "Rose", "Red", "Hosur Polyhouse Cut", 145, "bundle", 180, "Grade A Morning Harvest", today_str, 5, "Year-round", True, 12, 18, "/static/images/flowers/red-rose.png", False, "Direct Hosur greenhouse red roses ideal for bouquets and mandaps."),
        (s_kavitha, "Pink Paneer Rose", "Rose", "Pink", "Fragrant Country Paneer", 130, "bundle", 90, "Grade A Farm Fresh", yesterday_str, 4, "Year-round", True, 10, 12, "/static/images/flowers/pink-rose.png", True, "Aromatic blush-pink paneer roses prized for garlands and rose water."),
        (s_anand, "Yellow Button Rose", "Rose", "Yellow", "Sunny Miniature Spray", 140, "bundle", 110, "Grade A+ Polyhouse", today_str, 5, "Year-round", True, 10, 15, "/static/images/flowers/yellow-rose.png", False, "Bright canary-yellow button roses for festive centerpieces and gifting."),
        (s_ramesh, "White Bridal Rose", "Rose", "White", "Ivory Avalanche Cut", 175, "bundle", 75, "Grade A+ Morning Harvest", today_str, 5, "Year-round", True, 8, 14, "/static/images/flowers/white-rose.png", True, "Pure ivory-white roses selected for Christian weddings and floral arches."),
        (s_anand, "Orange Sunset Rose", "Rose", "Orange", "Tangerine Polyhouse Cut", 155, "bundle", 95, "Grade A+ Polyhouse", today_str, 5, "Year-round", True, 10, 15, "/static/images/flowers/orange-rose.png", True, "Glowing tangerine-orange roses cut fresh at dawn for vibrant floral decor."),
        (s_lakshmi, "Purple Lavender Rose", "Rose", "Purple", "Royal Lavender Cut", 185, "bundle", 65, "Grade A+ Morning Harvest", today_str, 5, "Year-round", True, 8, 12, "/static/images/flowers/purple-rose.png", False, "Fragrant lavender-purple roses prized for luxury bouquets and gifting."),

        # Jasmine (White)
        (s_lakshmi, "White Mysore Mallige (Jasmine)", "Jasmine (Mallige)", "White", "Gundu Mallige Buds", 420, "kg", 48, "Grade A+ Morning Harvest", today_str, 2, "Mar-Oct", True, 5, 10, "/static/images/flowers/white-jasmine.png", True, "Authentic GI-belt snowy white Mysore Mallige picked before sunrise."),
        (s_ramesh, "White Devanahalli Mallige (Jasmine)", "Jasmine (Mallige)", "White", "Tight Pooja Buds", 395, "kg", 35, "Grade A Morning Harvest", today_str, 2, "Mar-Oct", True, 5, 12, "/static/images/flowers/white-jasmine.png", False, "Tight pure-white jasmine buds graded for temple garlands and wedding strings."),

        # Marigold (Orange, Yellow)
        (s_anand, "Orange Marigold (Chendu Hoovu)", "Marigold (Chendu Hoovu)", "Orange", "African Giant Orange", 65, "kg", 350, "Grade A+ Morning Harvest", today_str, 4, "Year-round", True, 25, 20, "/static/images/flowers/orange-marigold.png", True, "Dense saffron-orange marigold blooms packed in crates for weddings & temples."),
        (s_ramesh, "Orange Marigold (Chendu Hoovu)", "Marigold (Chendu Hoovu)", "Orange", "Desi Saffron Chendu", 72, "kg", 220, "Grade A Morning Harvest", today_str, 4, "Year-round", True, 20, 15, "/static/images/flowers/orange-marigold.png", False, "Uniform saffron-orange head size for garlands and doorway torans."),
        (s_lakshmi, "Yellow Marigold (Golden Chendu)", "Marigold (Chendu Hoovu)", "Yellow", "Golden Yellow Giant", 68, "kg", 190, "Grade A Farm Fresh", today_str, 4, "Year-round", True, 20, 15, "/static/images/flowers/yellow-marigold.png", True, "Bright golden-yellow marigold heads picked fresh from Mysuru belt."),
        (s_kavitha, "Yellow Marigold (Golden Chendu)", "Marigold (Chendu Hoovu)", "Yellow", "Haldi Decor Grade", 62, "kg", 160, "Grade A Morning Harvest", today_str, 4, "Year-round", True, 20, 18, "/static/images/flowers/yellow-marigold.png", False, "Lemon-yellow marigold blooms specially sorted for Haldi ceremonies."),

        # Chrysanthemum (White, Yellow, Purple)
        (s_lakshmi, "White Chamanthi (Chrysanthemum)", "Chrysanthemum (Chamanthi)", "White", "Pooja White Button", 140, "kg", 95, "Grade A+ Morning Harvest", today_str, 5, "Sep-Feb", True, 15, 15, "/static/images/flowers/white-chrysanthemum.png", True, "Snow-white chamanthi flowers favored for daily pooja and floral carpets."),
        (s_anand, "Yellow Chamanthi (Chrysanthemum)", "Chrysanthemum (Chamanthi)", "Yellow", "Hosur Golden Chamanthi", 130, "kg", 110, "Grade A Morning Harvest", today_str, 5, "Sep-Feb", True, 15, 16, "/static/images/flowers/yellow-chrysanthemum.png", True, "Long-vase-life golden-yellow chrysanthemum blooms directly from Hosur."),
        (s_ramesh, "Purple Daisy Chamanthi", "Chrysanthemum (Chamanthi)", "Purple", "Lavender Cushion Pom", 155, "kg", 65, "Grade A+ Morning Harvest", today_str, 5, "Sep-Feb", True, 10, 12, "/static/images/flowers/purple-chrysanthemum.png", False, "Vibrant purple-violet chrysanthemum blooms for stage decor and bouquets."),

        # Lotus (Pink, White)
        (s_lakshmi, "Sacred Pink Lotus", "Lotus", "Pink", "108-Petal Pooja Lotus", 28, "piece", 260, "Grade A+ Dawn Harvest", today_str, 3, "Jun-Nov", True, 30, 18, "/static/images/flowers/pink-lotus.png", True, "Fresh pond-harvested pink lotuses wrapped in moist banana leaf."),
        (s_ramesh, "Sacred Pink Lotus", "Lotus", "Pink", "Temple Offering Lotus", 25, "piece", 180, "Grade A Farm Fresh", today_str, 3, "Jun-Nov", True, 25, 15, "/static/images/flowers/pink-lotus.png", False, "Clean open-ready pink lotus buds for temples and Varalakshmi pooja."),
        (s_lakshmi, "Sacred White Lotus", "Lotus", "White", "Saraswati White Kamal", 32, "piece", 120, "Grade A+ Dawn Harvest", today_str, 3, "Jun-Nov", True, 20, 15, "/static/images/flowers/white-lotus.png", False, "Pure white lotus blossoms harvested at dawn for special rituals."),

        # Lily (Pink, White, Orange)
        (s_anand, "Pink Oriental Lily", "Lily", "Pink", "5-Bloom Scented Stem", 260, "bundle", 64, "Grade A+ Polyhouse", today_str, 6, "Oct-Apr", True, 8, 14, "/static/images/flowers/pink-lily.png", True, "Tall fragrant pink Oriental lily stems for bridal bouquets and stage arches."),
        (s_ramesh, "White Asiatic Lily", "Lily", "White", "Pure Ivory Long Stem", 245, "bundle", 55, "Grade A+ Polyhouse", today_str, 6, "Oct-Apr", True, 8, 14, "/static/images/flowers/white-lily.png", False, "Crisp pure-white Asiatic lilies ideal for luxury floral arrangements."),
        (s_anand, "Orange Tiger Lily", "Lily", "Orange", "Flame Asiatic Cut", 230, "bundle", 48, "Grade A Polyhouse", today_str, 5, "Oct-Apr", True, 8, 12, "/static/images/flowers/orange-lily.png", False, "Bold fiery-orange lily blooms adding warm contrast to event backdrops."),

        # Sunflower (Yellow)
        (s_ramesh, "Golden Yellow Sunflower", "Sunflower", "Yellow", "Single-Stem Large Head", 150, "bundle", 75, "Grade A+ Morning Harvest", today_str, 5, "Year-round", True, 10, 15, "/static/images/flowers/yellow-sunflower.png", True, "Bright 6-inch golden-yellow sunflower heads packed in bundles of 5 stems."),

        # Kanakambara (Orange)
        (s_lakshmi, "Coral Orange Kanakambara", "Kanakambara", "Orange", "Coral Orange Fresh", 540, "kg", 22, "Grade A+ Morning Harvest", today_str, 2, "Feb-Sep", True, 3, 10, "/static/images/flowers/orange-kanakambara.png", False, "Vibrant coral-orange kanakambara ready for bridal hair venis."),
        (s_kavitha, "Coral Orange Kanakambara", "Kanakambara", "Orange", "Doddaballapur Grade A", 510, "kg", 18, "Grade A Farm Fresh", today_str, 2, "Feb-Sep", True, 3, 10, "/static/images/flowers/orange-kanakambara.png", False, "Morning-picked orange kanakambara flowers directly from small growers."),

        # Gerbera (Pink, Red, Yellow)
        (s_anand, "Pastel Pink Gerbera", "Gerbera", "Pink", "Polyhouse 10-Stem Pack", 110, "bundle", 140, "Grade A+ Polyhouse", today_str, 6, "Year-round", True, 15, 18, "/static/images/flowers/pink-gerbera.png", True, "Crisp, upright gerbera stems in soft rose-pink shades."),
        (s_ramesh, "Crimson Red Gerbera", "Gerbera", "Red", "Velvet Red 10-Stem Pack", 115, "bundle", 120, "Grade A+ Polyhouse", today_str, 6, "Year-round", True, 15, 15, "/static/images/flowers/red-gerbera.png", False, "Vibrant crimson-red gerbera daisies for reception bouquets and centerpieces."),
        (s_anand, "Sunny Yellow Gerbera", "Gerbera", "Yellow", "Golden Daisy 10-Stem", 105, "bundle", 130, "Grade A Polyhouse", today_str, 6, "Year-round", True, 15, 18, "/static/images/flowers/yellow-gerbera.png", False, "Bright yellow gerbera blooms grown in climate-controlled Hosur polyhouses."),

        # Crossandra (Orange, Yellow)
        (s_lakshmi, "Apricot Orange Crossandra (Aboli)", "Crossandra", "Orange", "Apricot Flame Blooms", 480, "kg", 28, "Grade A+ Morning Harvest", today_str, 2, "Jan-Oct", True, 4, 10, "/static/images/flowers/orange-crossandra.png", False, "Soft, bright apricot-orange crossandra flowers harvested at 4:30 AM."),
        (s_kavitha, "Yellow Crossandra", "Crossandra", "Yellow", "Golden Aboli Selection", 460, "kg", 20, "Grade A Farm Fresh", today_str, 2, "Jan-Oct", True, 4, 10, "/static/images/flowers/yellow-crossandra.png", False, "Rare sunny-yellow crossandra blooms prized for traditional venis."),
    ]

    flower_docs = []
    for spec in sample_specs:
        (
            sid, name, cat, color, variety, price, unit, stock, grade, hdate,
            shelf, season, bulk_ok, min_bulk, bulk_disc, img, feat, desc
        ) = spec
        sname, farm, city, pin, s_ver, s_rat = seller_lookup[sid]
        middleman_mrp = int(round(price * 1.28))
        flower_docs.append({
            "seller_id": sid,
            "seller_name": sname,
            "farm_name": farm,
            "seller_verified": s_ver,
            "city": city,
            "pincode": pin,
            "name": name,
            "category": cat,
            "color": color,
            "variety": variety,
            "price": price,
            "market_reference_price": middleman_mrp,
            "unit": unit,
            "stock_qty": stock,
            "freshness_grade": grade,
            "harvest_date": hdate,
            "shelf_life_days": shelf,
            "seasonal_availability": season,
            "bulk_available": bulk_ok,
            "min_bulk_qty": min_bulk,
            "bulk_discount_pct": bulk_disc,
            "image_url": img,
            "featured": feat,
            "active": True,
            "rating": s_rat,
            "review_count": 4,
            "description": desc,
            "created_at": now,
            "updated_at": now,
        })
    flower_res = db.flowers.insert_many(flower_docs)
    f_ids = flower_res.inserted_ids

    market_rates = [
        ("Rose", "Bengaluru KR Market", 140, 175, 210, 165, "bundle"),
        ("Rose", "Hosur Flower Hub", 130, 160, 190, 155, "bundle"),
        ("Jasmine (Mallige)", "Mysuru Mandi", 380, 440, 520, 410, "kg"),
        ("Jasmine (Mallige)", "Madurai Mallige Market", 360, 420, 490, 430, "kg"),
        ("Marigold (Chendu Hoovu)", "Bengaluru KR Market", 55, 75, 95, 70, "kg"),
        ("Marigold (Chendu Hoovu)", "Hosur Flower Hub", 50, 68, 85, 72, "kg"),
        ("Chrysanthemum (Chamanthi)", "Bengaluru KR Market", 120, 150, 180, 145, "kg"),
        ("Lotus", "Mysuru Mandi", 24, 32, 40, 30, "piece"),
        ("Lily", "Pune Floriculture Market", 240, 290, 340, 280, "bundle"),
        ("Sunflower", "Bengaluru KR Market", 135, 165, 195, 160, "bundle"),
        ("Kanakambara", "Madurai Mallige Market", 490, 560, 640, 540, "kg"),
        ("Gerbera", "Hosur Flower Hub", 95, 125, 150, 120, "bundle"),
        ("Crossandra", "Mysuru Mandi", 440, 510, 580, 495, "kg"),
    ]
    market_docs = []
    for cat, market, mn, md, mx, prev, unit in market_rates:
        change_pct = round(((md - prev) / prev) * 100, 1)
        market_docs.append({
            "category": cat,
            "market_name": market,
            "min_price": mn,
            "modal_price": md,
            "max_price": mx,
            "prev_modal_price": prev,
            "change_pct": change_pct,
            "unit": unit,
            "date": today_str,
            "updated_at": now,
        })
    db.market_prices.insert_many(market_docs)

    cat_base = {
        "Rose": (820, [1.25, 1.85, 1.0, 0.95, 1.05, 0.9, 0.95, 1.2, 1.3, 1.45, 1.65, 1.55]),
        "Jasmine (Mallige)": (640, [0.9, 1.15, 1.25, 1.45, 1.55, 1.2, 1.1, 1.35, 1.4, 1.5, 1.2, 1.05]),
        "Marigold (Chendu Hoovu)": (1450, [1.2, 1.1, 1.05, 1.15, 1.1, 0.9, 0.95, 1.45, 1.65, 1.95, 1.85, 1.3]),
        "Chrysanthemum (Chamanthi)": (760, [1.1, 1.0, 0.9, 0.85, 0.9, 0.95, 1.0, 1.25, 1.5, 1.7, 1.55, 1.35]),
        "Lotus": (520, [1.0, 0.95, 0.9, 0.95, 1.0, 1.1, 1.2, 1.55, 1.65, 1.85, 1.45, 1.1]),
        "Lily": (310, [1.15, 1.4, 1.05, 1.0, 1.1, 0.95, 0.95, 1.1, 1.2, 1.35, 1.5, 1.45]),
        "Sunflower": (380, [1.05, 1.2, 1.1, 1.05, 1.1, 1.0, 1.0, 1.1, 1.15, 1.25, 1.3, 1.2]),
        "Kanakambara": (290, [1.0, 1.1, 1.25, 1.4, 1.45, 1.15, 1.05, 1.3, 1.35, 1.4, 1.1, 1.0]),
        "Gerbera": (460, [1.1, 1.3, 1.05, 1.0, 1.15, 1.0, 1.0, 1.15, 1.25, 1.4, 1.55, 1.5]),
        "Crossandra": (270, [1.05, 1.1, 1.2, 1.35, 1.4, 1.1, 1.0, 1.25, 1.3, 1.35, 1.1, 1.0]),
    }
    festival_months = {1: 1, 2: 1, 4: 1, 8: 1, 9: 1, 10: 1, 11: 1, 12: 1}
    wedding_months = {1: 1, 2: 1, 4: 1, 5: 1, 11: 1, 12: 1}
    hist_docs = []
    for cat, (base_qty, mults) in cat_base.items():
        for m_idx, mult in enumerate(mults, start=1):
            fest = festival_months.get(m_idx, 0)
            wed = wedding_months.get(m_idx, 0)
            qty = int(round(base_qty * mult))
            hist_docs.append({
                "category": cat,
                "month": m_idx,
                "festival_flag": fest,
                "wedding_season": wed,
                "avg_temp_c": 22 + (m_idx % 6) * 2,
                "units_sold": qty,
            })
    db.historical_sales.insert_many(hist_docs)

    order1 = {
        "order_number": "FM-2026-1001",
        "buyer_id": b_priya,
        "buyer_name": "Priya Sharma",
        "buyer_email": "priya@buyer.in",
        "seller_id": s_ramesh,
        "seller_name": "Ramesh Gowda",
        "farm_name": "Green Valley Flower Farm",
        "items": [
            {
                "flower_id": f_ids[0],
                "name": "Red Dutch Rose",
                "category": "Rose",
                "unit": "bundle",
                "unit_price": 160,
                "quantity": 2,
                "is_bulk": False,
                "line_total": 320,
                "image_url": "/static/images/flowers/red-rose.png",
            }
        ],
        "subtotal": 320,
        "bulk_discount": 0,
        "delivery_fee": 35,
        "total": 355,
        "farmer_earnings": 304,
        "middleman_savings": 90,
        "status": "Delivered",
        "payment_method": "razorpay_test",
        "payment_status": "paid",
        "razorpay_payment_id": "pay_test_FM1001demo",
        "delivery_address": "12th Main, Indiranagar, Bengaluru 560034",
        "phone": "9900112233",
        "order_type": "household",
        "status_history": [
            {"status": "Pending", "note": "Order placed by customer", "timestamp": (now - timedelta(days=3)).isoformat()},
            {"status": "Confirmed", "note": "Accepted by Green Valley Flower Farm", "timestamp": (now - timedelta(days=3, hours=-2)).isoformat()},
            {"status": "Packed", "note": "Morning harvest packed in cool crate", "timestamp": (now - timedelta(days=2)).isoformat()},
            {"status": "Shipped", "note": "Dispatched from Devanahalli", "timestamp": (now - timedelta(days=2, hours=-3)).isoformat()},
            {"status": "Delivered", "note": "Delivered fresh to customer", "timestamp": (now - timedelta(days=1)).isoformat()},
        ],
        "created_at": now - timedelta(days=3),
        "updated_at": now - timedelta(days=1),
    }
    order2 = {
        "order_number": "FM-2026-1002",
        "buyer_id": b_kalyani,
        "buyer_name": "Kalyani Mandapa Events",
        "buyer_email": "events@kalyanimandapa.in",
        "seller_id": s_anand,
        "seller_name": "Anand Reddy",
        "farm_name": "Anand Sunbloom Farms",
        "items": [
            {
                "flower_id": f_ids[7],
                "name": "Orange Marigold (Chendu Hoovu)",
                "category": "Marigold (Chendu Hoovu)",
                "unit": "kg",
                "unit_price": 52,
                "quantity": 40,
                "is_bulk": True,
                "line_total": 2080,
                "image_url": "/static/images/flowers/orange-marigold.png",
            }
        ],
        "subtotal": 2600,
        "bulk_discount": 520,
        "delivery_fee": 0,
        "total": 2080,
        "farmer_earnings": 1976,
        "middleman_savings": 1248,
        "status": "Confirmed",
        "payment_method": "cod",
        "payment_status": "cod_pending",
        "delivery_address": "Basavanagudi Wedding Hall, Bengaluru 560004",
        "phone": "9900223344",
        "order_type": "wedding_bulk",
        "status_history": [
            {"status": "Pending", "note": "Bulk wedding order placed", "timestamp": (now - timedelta(hours=8)).isoformat()},
            {"status": "Confirmed", "note": "Farm confirmed 40 kg bulk harvest", "timestamp": (now - timedelta(hours=5)).isoformat()},
        ],
        "created_at": now - timedelta(hours=8),
        "updated_at": now - timedelta(hours=5),
    }
    db.orders.insert_many([order1, order2])

    db.reviews.insert_many([
        {
            "flower_id": f_ids[0],
            "seller_id": s_ramesh,
            "buyer_id": b_priya,
            "buyer_name": "Priya Sharma",
            "rating": 5,
            "comment": "Deep red roses arrived dewy and stayed fresh for 5 days!",
            "created_at": now - timedelta(days=1),
        },
        {
            "flower_id": f_ids[5],
            "seller_id": s_lakshmi,
            "buyer_id": b_priya,
            "buyer_name": "Priya Sharma",
            "rating": 5,
            "comment": "Fragrance filled the entire living room. Authentic snowy-white Mysore Mallige!",
            "created_at": now - timedelta(days=2),
        },
    ])

    db.complaints.insert_one({
        "user_id": b_priya,
        "user_name": "Priya Sharma",
        "user_email": "priya@buyer.in",
        "order_number": "FM-2026-1001",
        "subject": "Request invoice copy for bulk pooja event",
        "message": "Please enable downloadable GST/farm receipt for event reimbursement.",
        "status": "Open",
        "admin_reply": "",
        "created_at": now - timedelta(hours=10),
        "updated_at": now - timedelta(hours=10),
    })

    db.notifications.insert_many([
        {
            "user_id": b_priya,
            "title": "Order FM-2026-1001 Delivered",
            "message": "Your Red Dutch Rose order from Green Valley Flower Farm has been delivered.",
            "type": "order",
            "read": False,
            "created_at": now - timedelta(days=1),
        },
        {
            "user_id": s_anand,
            "title": "New Bulk Order Received (40 kg)",
            "message": "Kalyani Mandapa Events placed a bulk Orange Marigold order worth Rs 2,080.",
            "type": "order",
            "read": False,
            "created_at": now - timedelta(hours=8),
        },
        {
            "user_id": s_ramesh,
            "title": "Demand Surge Alert: Rose & Marigold",
            "message": "AI Demand Predictor forecasts +45% wedding season demand next week.",
            "type": "alert",
            "read": False,
            "created_at": now - timedelta(hours=4),
        },
    ])
    _sync_missing_catalog(db, seller_lookup, now, today_str, yesterday_str)
