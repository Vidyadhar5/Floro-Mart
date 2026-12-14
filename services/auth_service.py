from functools import wraps
from flask import session, jsonify, redirect, url_for, request
from db import get_db
from utils.helpers import parse_object_id


def get_current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    oid = parse_object_id(uid)
    if not oid:
        return None
    db = get_db()
    user = db.users.find_one({"_id": oid, "active": True})
    return user


def role_home_endpoint(user: dict) -> str:
    role = (user or {}).get("role")
    if role == "admin":
        return "pages.admin_dashboard"
    if role == "seller":
        return "pages.seller_dashboard"
    return "pages.home"


def login_required(roles=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required"}), 401
                return redirect(url_for("pages.auth_page", next=request.path))
            if roles and user.get("role") not in roles:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Permission denied for your role"}), 403
                return redirect(url_for(role_home_endpoint(user)))
            return fn(*args, **kwargs)
        return wrapper
    return decorator
