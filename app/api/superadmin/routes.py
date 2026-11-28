"""Superadmin routes — auth + clients/users CRUD (assignment-style thin handlers)."""

from __future__ import annotations

from uuid import UUID

from flask import g, request
from sqlalchemy.exc import IntegrityError

from app.api.superadmin import superadmin_bp
from app.api.superadmin.helper import (
    authenticate_superadmin,
    create_client,
    create_client_user,
    create_superadmin,
    get_client,
    get_client_user,
    list_client_users,
    list_clients,
    soft_delete_client,
    soft_delete_client_user,
    update_client,
    update_client_user,
)
from app.api.superadmin.serializer import (
    serialize_client,
    serialize_superadmin,
    serialize_user,
)
from app.api.superadmin.validators import (
    validate_client_create,
    validate_client_update,
    validate_client_user_create,
    validate_client_user_update,
    validate_login,
    validate_signup,
)
from app.common.auth import create_superadmin_token, require_superadmin
from app.common.response import Response
from app.extensions import db


@superadmin_bp.post("/auth/signup")
def signup():
    body = request.get_json(silent=True) or {}
    data, error = validate_signup(body)
    if error:
        return Response.bad_request(error, key="INVALID_FORM_DATA")

    try:
        row, message, key = create_superadmin(data)
        if message:
            return Response.conflict(message) if key == "USER_EXISTS" else Response.bad_request(message, key=key)
        token = create_superadmin_token(email=row.email, superadmin_id=row.id)
        return Response.success({"token": token, "superadmin": serialize_superadmin(row)})
    except IntegrityError:
        db.session.rollback()
        return Response.conflict("Superadmin already exists.")
    except Exception:
        db.session.rollback()
        return Response.server_error()


@superadmin_bp.post("/auth/login")
def login():
    body = request.get_json(silent=True) or {}
    data, error = validate_login(body)
    if error:
        return Response.bad_request(error, key="INVALID_FORM_DATA")

    row, message, key = authenticate_superadmin(data["email"], data["password"])
    if message:
        return Response.forbidden(message, key=key or "INVALID_CREDENTIALS")

    token = create_superadmin_token(email=row.email, superadmin_id=row.id)
    return Response.success({"token": token, "superadmin": serialize_superadmin(row)})


@superadmin_bp.post("/auth/logout")
@require_superadmin
def logout():
    return Response.success({"message": "Logged out successfully"})


@superadmin_bp.get("/auth/me")
@require_superadmin
def me():
    return Response.success(serialize_superadmin(g.superadmin))


@superadmin_bp.get("/clients")
@require_superadmin
def clients_list():
    rows = list_clients()
    return Response.success([serialize_client(row) for row in rows])


@superadmin_bp.post("/clients")
@require_superadmin
def clients_create():
    body = request.get_json(silent=True) or {}
    data, error = validate_client_create(body)
    if error:
        return Response.bad_request(error, key="INVALID_FORM_DATA")

    try:
        client = create_client(data["name"])
        return Response.success(serialize_client(client), status_code=201)
    except Exception:
        db.session.rollback()
        return Response.server_error()


@superadmin_bp.get("/clients/<uuid:client_id>")
@require_superadmin
def clients_get(client_id: UUID):
    client = get_client(client_id)
    if client is None:
        return Response.not_found("Client not found.", key="CLIENT_NOT_FOUND")
    return Response.success(serialize_client(client))


@superadmin_bp.patch("/clients/<uuid:client_id>")
@require_superadmin
def clients_update(client_id: UUID):
    client = get_client(client_id)
    if client is None:
        return Response.not_found("Client not found.", key="CLIENT_NOT_FOUND")

    body = request.get_json(silent=True) or {}
    data, error = validate_client_update(body)
    if error:
        return Response.bad_request(error, key="INVALID_FORM_DATA")

    try:
        client = update_client(client, data["name"])
        return Response.success(serialize_client(client))
    except Exception:
        db.session.rollback()
        return Response.server_error()


@superadmin_bp.delete("/clients/<uuid:client_id>")
@require_superadmin
def clients_delete(client_id: UUID):
    client = get_client(client_id)
    if client is None:
        return Response.not_found("Client not found.", key="CLIENT_NOT_FOUND")

    try:
        client = soft_delete_client(client)
        return Response.success(serialize_client(client))
    except Exception:
        db.session.rollback()
        return Response.server_error()


@superadmin_bp.get("/clients/<uuid:client_id>/users")
@require_superadmin
def client_users_list(client_id: UUID):
    client = get_client(client_id)
    if client is None:
        return Response.not_found("Client not found.", key="CLIENT_NOT_FOUND")
    rows = list_client_users(client_id)
    return Response.success([serialize_user(row) for row in rows])


@superadmin_bp.post("/clients/<uuid:client_id>/users")
@require_superadmin
def client_users_create(client_id: UUID):
    client = get_client(client_id)
    if client is None:
        return Response.not_found("Client not found.", key="CLIENT_NOT_FOUND")

    body = request.get_json(silent=True) or {}
    data, error = validate_client_user_create(body)
    if error:
        return Response.bad_request(error, key="INVALID_FORM_DATA")

    try:
        user, message, key = create_client_user(client_id, data)
        if message:
            return Response.conflict(message) if key == "USER_EXISTS" else Response.bad_request(message, key=key)
        return Response.success(serialize_user(user), status_code=201)
    except IntegrityError:
        db.session.rollback()
        return Response.conflict("User already exists.")
    except Exception:
        db.session.rollback()
        return Response.server_error()


@superadmin_bp.patch("/users/<uuid:user_id>")
@require_superadmin
def client_users_update(user_id: UUID):
    user = get_client_user(user_id)
    if user is None:
        return Response.not_found("User not found.", key="USER_NOT_FOUND")

    body = request.get_json(silent=True) or {}
    data, error = validate_client_user_update(body)
    if error:
        return Response.bad_request(error, key="INVALID_FORM_DATA")

    try:
        user = update_client_user(user, data)
        return Response.success(serialize_user(user))
    except Exception:
        db.session.rollback()
        return Response.server_error()


@superadmin_bp.delete("/users/<uuid:user_id>")
@require_superadmin
def client_users_delete(user_id: UUID):
    user = get_client_user(user_id)
    if user is None:
        return Response.not_found("User not found.", key="USER_NOT_FOUND")

    try:
        user = soft_delete_client_user(user)
        return Response.success(serialize_user(user))
    except Exception:
        db.session.rollback()
        return Response.server_error()
