import os
from flask import Flask
from config import Config
from db import get_db
from routes.pages import pages_bp
from routes.auth_routes import auth_bp
from routes.flower_routes import flower_bp
from routes.order_routes import order_bp
from routes.admin_routes import admin_bp
from utils.helpers import ensure_upload_dir
from utils.image_gen import generate_flower_images


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    ensure_upload_dir()
    generate_flower_images(os.path.join(app.root_path, "static", "images", "flowers"))

    with app.app_context():
        get_db()

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(flower_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(admin_bp)

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True)
