from flask import Blueprint

api_bp = Blueprint("api", __name__)

from app.api import health  # noqa: E402, F401
from app.api.clients import clients_bp  # noqa: E402, F401
from app.api.superadmin import superadmin_bp  # noqa: E402, F401
from app.api.users import users_bp  # noqa: E402, F401

api_bp.register_blueprint(users_bp, url_prefix="/users")
api_bp.register_blueprint(clients_bp, url_prefix="/clients")
api_bp.register_blueprint(superadmin_bp, url_prefix="/superadmin")
