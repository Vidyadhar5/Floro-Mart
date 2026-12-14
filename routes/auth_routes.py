import random
import re
from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db
from services.auth_service import get_current_user, login_required
from utils.helpers import serialize_doc

auth_bp = Blueprint("auth", __name__, url_prefix="/api")


def _safe_user(user: dict) -> dict:
    doc = serialize_doc(user)
    if doc:
        doc.pop("password_hash", None)
        doc.pop("reset_code", None)
        doc.pop("reset_expires", None)
    return doc


def _normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) > 10 and digits.startswith("91"):
        digits = digits[-10:]
    return digits


def _check_expected_role(user: dict, expected_role: str):
    if not expected_role:
        return None
    actual = (user.get("role") or "buyer").lower()
    if actual == expected_role:
        return None
    portal_map = {
        "buyer": ("Buyer", "/buyer/login"),
        "seller": ("Farmer / Seller", "/seller/login"),
        "admin": ("Admin", "/admin/login"),
    }
    actual_label, redirect_url = portal_map.get(actual, ("User", "/login"))
    expected_label, _ = portal_map.get(expected_role, ("Portal", "/login"))
    return jsonify({
        "error": f"This account is registered as a {actual_label}. Please sign in through the {actual_label} Portal instead of the {expected_label} Portal.",
        "redirect_login": redirect_url,
        "actual_role": actual,
    }), 403


@auth_bp.route("/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = (data.get("role") or "buyer").strip().lower()
    phone = _normalize_phone(data.get("phone") or "")
    city = (data.get("city") or "Bengaluru").strip()
    pincode = (data.get("pincode") or "").strip()
    address = (data.get("address") or "").strip()
    farm_name = (data.get("farm_name") or "").strip()

    if role not in ("buyer", "seller"):
        return jsonify({"error": "Role must be buyer or seller"}), 400
    if not name or (not email and not phone) or len(password) < 6:
        return jsonify({"error": "Name, email or phone number, and password (min 6 chars) are required"}), 400
    if role == "seller" and not farm_name:
        return jsonify({"error": "Farm / Nursery name is required for Farmer/Seller registration"}), 400

    db = get_db()
    if email and db.users.find_one({"email": email}):
        return jsonify({"error": "An account with this email already exists"}), 409
    if phone and db.users.find_one({"phone": phone}):
        return jsonify({"error": "An account with this phone number already exists"}), 409

    now = datetime.now(timezone.utc)
    user_doc = {
        "name": name,
        "password_hash": generate_password_hash(password),
        "role": role,
        "auth_provider": "password",
        "farm_name": farm_name if role == "seller" else "",
        "city": city,
        "pincode": pincode,
        "address": address,
        "verified": True if role == "buyer" else False,
        "active": True,
        "rating": 5.0 if role == "seller" else None,
        "review_count": 0,
        "created_at": now,
    }
    if email:
        user_doc["email"] = email
    if phone:
        user_doc["phone"] = phone

    res = db.users.insert_one(user_doc)
    user_doc["_id"] = res.inserted_id

    # Do NOT auto-login: return created confirmation and ask user to sign in
    return jsonify({
        "message": "Account created successfully! Please sign in to continue.",
        "login_identifier": email or phone,
        "user": _safe_user(user_doc),
    }), 201


@auth_bp.route("/auth/phone/send-otp", methods=["POST"])
def send_phone_otp():
    data = request.get_json(silent=True) or {}
    phone = _normalize_phone(data.get("phone") or "")
    purpose = (data.get("purpose") or "register").strip().lower()
    expected_role = (data.get("expected_role") or "").strip().lower()

    if len(phone) < 10:
        return jsonify({"error": "Please enter a valid 10-digit phone number"}), 400

    db = get_db()
    if purpose == "login":
        existing_user = db.users.find_one({"phone": phone})
        if not existing_user:
            return jsonify({"error": "No account registered with this phone number"}), 404
        role_err = _check_expected_role(existing_user, expected_role)
        if role_err:
            return role_err
    if purpose == "register" and db.users.find_one({"phone": phone}):
        return jsonify({"error": "An account with this phone number already exists"}), 409

    otp = f"{random.randint(100000, 999999)}"
    now = datetime.now(timezone.utc)
    db.otp_codes.update_one(
        {"phone": phone, "purpose": purpose},
        {"$set": {"otp": otp, "expires_at": now + timedelta(minutes=10), "updated_at": now}},
        upsert=True,
    )
    return jsonify({
        "message": f"OTP sent to {phone} (valid 10 minutes).",
        "demo_otp": otp,
    })


@auth_bp.route("/auth/phone/register", methods=["POST"])
def phone_register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    phone = _normalize_phone(data.get("phone") or "")
    otp = (data.get("otp") or "").strip()
    password = data.get("password") or ""
    role = (data.get("role") or "buyer").strip().lower()
    farm_name = (data.get("farm_name") or "").strip()
    city = (data.get("city") or "Bengaluru").strip()
    address = (data.get("address") or "").strip()

    if role not in ("buyer", "seller"):
        return jsonify({"error": "Role must be buyer or seller"}), 400
    if not name or len(phone) < 10 or not otp:
        return jsonify({"error": "Name, valid phone number, and OTP are required"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password (min 6 chars) is required"}), 400
    if role == "seller" and not farm_name:
        return jsonify({"error": "Farm / Nursery name is required for Farmer/Seller"}), 400

    db = get_db()
    otp_rec = db.otp_codes.find_one({"phone": phone, "purpose": "register"})
    if not otp_rec or otp_rec.get("otp") != otp:
        return jsonify({"error": "Invalid or unrequested phone OTP"}), 400

    exp = otp_rec.get("expires_at")
    if exp and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp and datetime.now(timezone.utc) > exp:
        return jsonify({"error": "OTP expired. Please request a new OTP."}), 400

    if db.users.find_one({"phone": phone}):
        return jsonify({"error": "Phone number is already registered"}), 409

    now = datetime.now(timezone.utc)
    user_doc = {
        "name": name,
        "phone": phone,
        "password_hash": generate_password_hash(password),
        "role": role,
        "auth_provider": "phone",
        "farm_name": farm_name if role == "seller" else "",
        "city": city,
        "pincode": "",
        "address": address or city,
        "verified": True if role == "buyer" else False,
        "active": True,
        "rating": 5.0 if role == "seller" else None,
        "review_count": 0,
        "created_at": now,
    }
    res = db.users.insert_one(user_doc)
    user_doc["_id"] = res.inserted_id
    db.otp_codes.delete_many({"phone": phone, "purpose": "register"})

    return jsonify({
        "message": "Account created successfully with phone number! Please sign in to continue.",
        "login_identifier": phone,
        "user": _safe_user(user_doc),
    }), 201


@auth_bp.route("/auth/phone/login", methods=["POST"])
def phone_otp_login():
    data = request.get_json(silent=True) or {}
    phone = _normalize_phone(data.get("phone") or "")
    otp = (data.get("otp") or "").strip()
    expected_role = (data.get("expected_role") or "").strip().lower()

    if len(phone) < 10 or not otp:
        return jsonify({"error": "Phone number and 6-digit OTP are required"}), 400

    db = get_db()
    otp_rec = db.otp_codes.find_one({"phone": phone, "purpose": "login"})
    if not otp_rec or otp_rec.get("otp") != otp:
        return jsonify({"error": "Invalid OTP"}), 400

    exp = otp_rec.get("expires_at")
    if exp and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp and datetime.now(timezone.utc) > exp:
        return jsonify({"error": "OTP expired"}), 400

    user = db.users.find_one({"phone": phone})
    if not user:
        return jsonify({"error": "No account found for this phone number"}), 404
    role_err = _check_expected_role(user, expected_role)
    if role_err:
        return role_err
    if not user.get("active", True):
        return jsonify({"error": "Account is suspended"}), 403

    db.otp_codes.delete_many({"phone": phone, "purpose": "login"})
    session["user_id"] = str(user["_id"])
    return jsonify({"message": "Signed in with phone OTP!", "user": _safe_user(user)})


@auth_bp.route("/auth/google", methods=["POST"])
def google_auth():
    data = request.get_json(silent=True) or {}
    mode = (data.get("mode") or "login").strip().lower()
    email = (data.get("email") or "").strip().lower()
    name = (data.get("name") or "").strip()
    role = (data.get("role") or "buyer").strip().lower()
    farm_name = (data.get("farm_name") or "").strip()
    city = (data.get("city") or "Bengaluru").strip()

    if not email or "@" not in email:
        return jsonify({"error": "Please enter a valid Google email address"}), 400

    db = get_db()
    existing = db.users.find_one({"email": email})

    if mode == "register":
        if existing:
            return jsonify({"error": "This Google email is already registered. Please sign in."}), 409
        if role not in ("buyer", "seller"):
            role = "buyer"
        if not name:
            name = email.split("@")[0].replace(".", " ").title()
        if role == "seller" and not farm_name:
            farm_name = f"{name} Flower Farm"

        now = datetime.now(timezone.utc)
        user_doc = {
            "name": name,
            "email": email,
            "password_hash": generate_password_hash(f"google_oauth_{random.randint(100000,999999)}"),
            "role": role,
            "auth_provider": "google",
            "farm_name": farm_name if role == "seller" else "",
            "city": city,
            "pincode": "",
            "address": city,
            "verified": True if role == "buyer" else False,
            "active": True,
            "rating": 5.0 if role == "seller" else None,
            "review_count": 0,
            "created_at": now,
        }
        res = db.users.insert_one(user_doc)
        user_doc["_id"] = res.inserted_id
        # Do NOT auto-login; show success and prompt login
        return jsonify({
            "message": "Account created successfully with Google! Please sign in to open Flower Market.",
            "login_identifier": email,
            "user": _safe_user(user_doc),
        }), 201

    # mode == "login"
    expected_role = (data.get("expected_role") or "").strip().lower()
    if not existing:
        return jsonify({"error": "No Google account found for this Gmail. Please create an account with Google first."}), 404
    role_err = _check_expected_role(existing, expected_role)
    if role_err:
        return role_err
    if not existing.get("active", True):
        return jsonify({"error": "Account is suspended. Please contact support."}), 403

    session["user_id"] = str(existing["_id"])
    return jsonify({"message": "Signed in with Google!", "user": _safe_user(existing)})


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("identifier") or data.get("email") or "").strip()
    password = data.get("password") or ""
    expected_role = (data.get("expected_role") or "").strip().lower()

    if not identifier or not password:
        return jsonify({"error": "Email/Phone and password are required"}), 400

    db = get_db()
    if "@" in identifier:
        user = db.users.find_one({"email": identifier.lower()})
    else:
        phone = _normalize_phone(identifier)
        user = db.users.find_one({"phone": phone}) or db.users.find_one({"email": identifier.lower()})

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email/phone or password"}), 401
    role_err = _check_expected_role(user, expected_role)
    if role_err:
        return role_err
    if not user.get("active", True):
        return jsonify({"error": "Account is suspended. Please contact support."}), 403

    session["user_id"] = str(user["_id"])
    return jsonify({"message": "Logged in successfully", "user": _safe_user(user)})


@auth_bp.route("/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"})


@auth_bp.route("/auth/me", methods=["GET"])
def me():
    user = get_current_user()
    if not user:
        return jsonify({"user": None})
    return jsonify({"user": _safe_user(user)})


@auth_bp.route("/auth/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email:
        return jsonify({"error": "Email is required"}), 400

    db = get_db()
    user = db.users.find_one({"email": email})
    if not user:
        return jsonify({"error": "No account found with this email"}), 404

    code = f"{random.randint(100000, 999999)}"
    expires = datetime.now(timezone.utc) + timedelta(minutes=15)
    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"reset_code": code, "reset_expires": expires}},
    )
    return jsonify({
        "message": "Password reset code generated (valid for 15 minutes).",
        "demo_reset_code": code,
    })


@auth_bp.route("/auth/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    code = (data.get("reset_code") or "").strip()
    new_password = data.get("new_password") or ""

    if not email or not code or len(new_password) < 6:
        return jsonify({"error": "Email, 6-digit reset code, and new password (min 6 chars) are required"}), 400

    db = get_db()
    user = db.users.find_one({"email": email})
    if not user or user.get("reset_code") != code:
        return jsonify({"error": "Invalid email or reset code"}), 400

    exp = user.get("reset_expires")
    if exp and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp and datetime.now(timezone.utc) > exp:
        return jsonify({"error": "Reset code has expired. Please request a new one."}), 400

    db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {"password_hash": generate_password_hash(new_password)},
            "$unset": {"reset_code": "", "reset_expires": ""},
        },
    )
    return jsonify({"message": "Password updated successfully. You can now sign in."})


@auth_bp.route("/profile", methods=["PUT"])
@login_required()
def update_profile():
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    updates = {}
    for field in ("name", "phone", "city", "pincode", "address", "farm_name"):
        if field in data:
            val = (data.get(field) or "").strip()
            if field == "name" and not val:
                return jsonify({"error": "Name cannot be empty"}), 400
            if field == "phone":
                val = _normalize_phone(val)
            updates[field] = val

    if data.get("new_password"):
        cur_pw = data.get("current_password") or ""
        if not check_password_hash(user["password_hash"], cur_pw):
            return jsonify({"error": "Current password is incorrect"}), 400
        if len(data["new_password"]) < 6:
            return jsonify({"error": "New password must be at least 6 characters"}), 400
        updates["password_hash"] = generate_password_hash(data["new_password"])

    if updates:
        db = get_db()
        db.users.update_one({"_id": user["_id"]}, {"$set": updates})
        if user.get("role") == "seller":
            flower_sync = {}
            if "name" in updates:
                flower_sync["seller_name"] = updates["name"]
            if "farm_name" in updates and updates["farm_name"]:
                flower_sync["farm_name"] = updates["farm_name"]
            if "city" in updates:
                flower_sync["city"] = updates["city"]
            if "pincode" in updates:
                flower_sync["pincode"] = updates["pincode"]
            if flower_sync:
                db.flowers.update_many({"seller_id": user["_id"]}, {"$set": flower_sync})

    updated = get_db().users.find_one({"_id": user["_id"]})
    return jsonify({"message": "Profile updated successfully", "user": _safe_user(updated)})
