"""Shared query helpers — search, filters, ordering (ORM).

Pattern adapted from shared-api `search_str` / list helpers, for Flask-SQLAlchemy models.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from sqlalchemy import String, cast, or_


def _model_column(model: type, name: str):
    return getattr(model, name, None) if name else None


def _sanitize_search_value(value: str) -> str:
    """Strip surrounding quotes so `'matter manag'` matches like Matter Management."""
    text = (value or "").strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        return text[1:-1].strip()
    return text


def apply_list_query(
    query: Any,
    model: type,
    *,
    search_key: str = "",
    columns_to_search: Sequence[str] | None = None,
    columns_filter: Mapping[str, Any] | None = None,
    sort_column: str | None = None,
    sort_direction: str = "desc",
):
    """
    Apply text search, column filters, and ordering to a SQLAlchemy query.

    Args:
        query: Base Flask-SQLAlchemy / SQLAlchemy query (e.g. ``Model.query``).
        model: ORM model class (used to resolve column attributes).
        search_key: Free-text search string (matched with ILIKE %value% across columns).
        columns_to_search: Column names to OR-search with ``search_key``.
        columns_filter: Exact / IN filters. Keys are column names.
            - scalar → equality
            - list/tuple/set → ``IN (...)``
            - None / "" skipped
        sort_column: Column name to order by (must exist on model).
        sort_direction: ``asc`` or ``desc`` (default ``desc``).

    Returns:
        The modified query (not executed).
    """
    filters = dict(columns_filter or {})

    for column_name, value in filters.items():
        if value is None or value == "":
            continue
        column = _model_column(model, column_name)
        if column is None:
            continue
        if isinstance(value, (list, tuple, set)):
            values = [item for item in value if item is not None and item != ""]
            if not values:
                continue
            query = query.filter(column.in_(list(values)))
        else:
            query = query.filter(column == value)

    normalized = _sanitize_search_value(search_key or "")
    if normalized in {"", "%", "%%"}:
        normalized = ""

    if normalized and columns_to_search:
        pattern = f"%{normalized}%"
        search_clauses = [
            cast(_model_column(model, name), String).ilike(pattern)
            for name in columns_to_search
            if _model_column(model, name) is not None
        ]
        if search_clauses:
            query = query.filter(or_(*search_clauses))

    direction = (sort_direction or "desc").strip().lower()
    if direction not in {"asc", "desc"}:
        direction = "desc"

    order_col = _model_column(model, sort_column) if sort_column else None
    if order_col is None:
        order_col = _model_column(model, "date_added") or _model_column(model, "id")

    if order_col is not None:
        query = query.order_by(order_col.asc() if direction == "asc" else order_col.desc())

    return query


def paginate_query(
    query: Any,
    *,
    page: int = 1,
    per_page: int = 20,
    show_all: bool = False,
) -> tuple[list[Any], int, int, int]:
    """
    Paginate a query.

    Returns:
        (rows, total_pages, total_items, page)
    """
    if show_all:
        rows = query.all()
        total = len(rows)
        return rows, 1 if total else 0, total, 1

    page_number = page if page and page > 0 else 1
    items_per_page = per_page if per_page and per_page > 0 else 20

    total_items = query.order_by(None).count()
    total_pages = (total_items + items_per_page - 1) // items_per_page if total_items else 0
    rows = query.limit(items_per_page).offset((page_number - 1) * items_per_page).all()
    return rows, total_pages, total_items, page_number
