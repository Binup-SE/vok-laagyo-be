"""DB helpers for clients CRUD."""

from __future__ import annotations

from typing import Any, Mapping, Sequence
from uuid import UUID

from app.common.helper import apply_list_query, paginate_query
from app.extensions import db
from app.models import Client

DEFAULT_CLIENT_SEARCH_COLUMNS = ("name", "id")


def list_clients(
    *,
    include_deleted: bool = False,
    search_key: str = "",
    columns_to_search: Sequence[str] | None = None,
    columns_filter: Mapping[str, Any] | None = None,
    sort_column: str = "date_added",
    sort_direction: str = "desc",
    page: int = 1,
    per_page: int = 50,
    show_all: bool = True,
) -> tuple[list[Client], int, int, int]:
    """
    List clients with optional search / filters / ordering / pagination.

    Returns:
        (rows, total_pages, total_items, page)
    """
    query = Client.query
    filters: dict[str, Any] = dict(columns_filter or {})
    if not include_deleted and "is_deleted" not in filters:
        filters["is_deleted"] = False

    query = apply_list_query(
        query,
        Client,
        search_key=search_key,
        columns_to_search=columns_to_search or DEFAULT_CLIENT_SEARCH_COLUMNS,
        columns_filter=filters,
        sort_column=sort_column,
        sort_direction=sort_direction,
    )
    return paginate_query(query, page=page, per_page=per_page, show_all=show_all)


def get_client(client_id: UUID) -> Client | None:
    return Client.query.filter_by(id=client_id, is_deleted=False).first()


def create_client(name: str, *, actor_id: UUID | None = None) -> Client:
    client = Client(name=name, is_deleted=False, added_by=actor_id, updated_by=actor_id)
    db.session.add(client)
    db.session.flush()
    from app.api.restaurant.helper import new_restaurant
    db.session.add(new_restaurant(client, actor_id))
    db.session.commit()
    return client


def update_client(client: Client, name: str, *, actor_id: UUID | None = None) -> Client:
    client.name = name
    if actor_id is not None:
        client.updated_by = actor_id
    db.session.commit()
    return client


def soft_delete_client(client: Client, *, actor_id: UUID | None = None) -> Client:
    client.is_deleted = True
    if actor_id is not None:
        client.updated_by = actor_id
    db.session.commit()
    return client
