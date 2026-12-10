from flask import Blueprint

api_bp = Blueprint("api", __name__)

from app.api import health  # noqa: E402, F401
from app.api.clients import clients_bp  # noqa: E402, F401
from app.api.superadmin import superadmin_bp  # noqa: E402, F401
from app.api.users import users_bp  # noqa: E402, F401

api_bp.register_blueprint(users_bp, url_prefix="/users")
api_bp.register_blueprint(clients_bp, url_prefix="/clients")
api_bp.register_blueprint(superadmin_bp, url_prefix="/superadmin")
from app.api.restaurant import restaurant_bp, public_restaurant_bp
from app.api.files import files_bp

api_bp.register_blueprint(restaurant_bp, url_prefix="/restaurant")
api_bp.register_blueprint(public_restaurant_bp, url_prefix="/public/restaurants")
api_bp.register_blueprint(files_bp, url_prefix="/files")
# Existing image-upload callers remain compatible while clients move to /files.
api_bp.register_blueprint(files_bp, url_prefix="/images", name="legacy_images")
