"""Clients routes — superadmin-only CRUD."""

from __future__ import annotations

from uuid import UUID

from flask import g, request

from app.api.clients import clients_bp
from app.api.clients.helper import (
    create_client,
    get_client,
    list_clients,
    soft_delete_client,
    update_client,
)
from app.api.clients.serializer import serialize_client
from app.api.clients.validators import validate_client_create, validate_client_update
from app.common.auth import require_superadmin
from app.common.response import Response
from app.extensions import db


@clients_bp.get("")
@require_superadmin
def clients_list():
    search_key = (request.args.get("query") or request.args.get("q") or "").strip()
    sort_column = (request.args.get("sort") or "date_added").strip()
    sort_direction = (request.args.get("order") or "desc").strip().lower()
    show_all = (request.args.get("show_all") or "1").strip().lower() in {"1", "true", "yes"}
    try:
        page = int(request.args.get("page") or 1)
    except ValueError:
        page = 1
    try:
        per_page = int(request.args.get("per_page") or 50)
    except ValueError:
        per_page = 50

    columns_filter: dict = {}
    if "is_deleted" in request.args:
        raw = (request.args.get("is_deleted") or "").strip().lower()
        if raw in {"1", "true", "yes"}:
            columns_filter["is_deleted"] = True
        elif raw in {"0", "false", "no"}:
            columns_filter["is_deleted"] = False

    rows, total_pages, total_items, page_number = list_clients(
        include_deleted="is_deleted" in columns_filter,
        search_key=search_key,
        columns_to_search=["name", "id"],
        columns_filter=columns_filter or None,
        sort_column=sort_column,
        sort_direction=sort_direction,
        page=page,
        per_page=per_page,
        show_all=show_all,
    )
    return Response.success(
        {
            "result": [serialize_client(row) for row in rows],
            "total_items": total_items,
            "total_pages": total_pages,
            "page": page_number,
        }
    )


@clients_bp.post("")
@require_superadmin
def clients_create():
    body = request.get_json(silent=True) or {}
    data, error = validate_client_create(body)
    if error:
        return Response.bad_request(error, key="INVALID_FORM_DATA")

    try:
        client = create_client(data["name"], actor_id=g.superadmin.id)
        return Response.success(serialize_client(client), status_code=201)
    except Exception:
        db.session.rollback()
        return Response.server_error()


@clients_bp.get("/<uuid:client_id>")
@require_superadmin
def clients_get(client_id: UUID):
    client = get_client(client_id)
    if client is None:
        return Response.not_found("Client not found.", key="CLIENT_NOT_FOUND")
    return Response.success(serialize_client(client))


@clients_bp.patch("/<uuid:client_id>")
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
        client = update_client(client, data["name"], actor_id=g.superadmin.id)
        return Response.success(serialize_client(client))
    except Exception:
        db.session.rollback()
        return Response.server_error()


@clients_bp.delete("/<uuid:client_id>")
@require_superadmin
def clients_delete(client_id: UUID):
    client = get_client(client_id)
    if client is None:
        return Response.not_found("Client not found.", key="CLIENT_NOT_FOUND")

    try:
        client = soft_delete_client(client, actor_id=g.superadmin.id)
        return Response.success(serialize_client(client))
    except Exception:
        db.session.rollback()
        return Response.server_error()
