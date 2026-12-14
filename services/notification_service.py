from datetime import datetime, timezone
from db import get_db
from utils.helpers import parse_object_id


def create_notification(user_id, title: str, message: str, ntype: str = "order"):
    db = get_db()
    uid = parse_object_id(str(user_id))
    if not uid:
        return
    db.notifications.insert_one({
        "user_id": uid,
        "title": title,
        "message": message,
        "type": ntype,
        "read": False,
        "created_at": datetime.now(timezone.utc),
    })


def broadcast_seller_alert(title: str, message: str):
    db = get_db()
    sellers = db.users.find({"role": "seller", "active": True}, {"_id": 1})
    now = datetime.now(timezone.utc)
    docs = [
        {
            "user_id": s["_id"],
            "title": title,
            "message": message,
            "type": "alert",
            "read": False,
            "created_at": now,
        }
        for s in sellers
    ]
    if docs:
        db.notifications.insert_many(docs)
