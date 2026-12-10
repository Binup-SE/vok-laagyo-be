from __future__ import annotations

from flask import Flask

from app.api import api_bp
from app.common.exceptions import AppError
from app.common.response import Response
from app.config import Config
from app.extensions import db, migrate


def create_app(config_object: type[Config] | Config | None = None) -> Flask:
    app = Flask(__name__)
    cfg = config_object() if isinstance(config_object, type) else (config_object or Config())
    app.config.from_mapping(
        ENV=cfg.ENV,
        SECRET_KEY=cfg.SECRET_KEY,
        SQLALCHEMY_DATABASE_URI=cfg.SQLALCHEMY_DATABASE_URI,
        SQLALCHEMY_TRACK_MODIFICATIONS=cfg.SQLALCHEMY_TRACK_MODIFICATIONS,
        SQLALCHEMY_ENGINE_OPTIONS=cfg.SQLALCHEMY_ENGINE_OPTIONS,
        BASE_DOMAIN=cfg.BASE_DOMAIN,
        ALLOW_PATH_TENANT=cfg.ALLOW_PATH_TENANT,
        JWT_EXPIRE_MINUTES=cfg.JWT_EXPIRE_MINUTES,
        MAX_CONTENT_LENGTH=cfg.MAX_CONTENT_LENGTH,
        **{key: getattr(cfg, key) for key in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_STORAGE_BUCKET", "SUPABASE_PRIVATE_STORAGE_BUCKET")},
    )

    db.init_app(app)
    migrate.init_app(app, db)

    # Import models so Flask-Migrate / Alembic see metadata
    from app import models  # noqa: F401

    app.register_blueprint(api_bp, url_prefix="/api")
    _register_error_handlers(app)
    _register_db_hooks(app)

    from seeds.cli import register_seed_commands

    register_seed_commands(app)

    return app


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(413)
    def _handle_large_upload(_exc):
        return Response.error("Choose a file under 20 MB (images under 5 MB).", key="UPLOAD_TOO_LARGE", status_code=413)

    @app.errorhandler(AppError)
    def _handle_app_error(exc: AppError):
        return Response.from_error(exc)

    @app.errorhandler(404)
    def _handle_not_found(_exc):
        return Response.not_found("Not found")

    @app.errorhandler(500)
    def _handle_server_error(_exc):
        return Response.server_error()


def _register_db_hooks(app: Flask) -> None:
    @app.teardown_request
    def _cleanup_db(exc=None):
        db.session.remove()
