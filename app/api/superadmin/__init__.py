from flask import Blueprint

superadmin_bp = Blueprint("superadmin", __name__)

from app.api.superadmin import routes  # noqa: E402, F401
