"""Standardized pagination helper shared between Person A and Person B APIs."""

from __future__ import annotations

import math
from typing import Any, Sequence, TypeVar

T = TypeVar("T")


def paginate_list(
    items: Sequence[T],
    *,
    page: int = 1,
    page_size: int = 10,
    max_page_size: int = 100,
) -> dict[str, Any]:
    """Slice `items` and return the agreed A<->B pagination envelope."""
    safe_page = max(1, int(page))
    safe_size = max(1, min(int(page_size), max_page_size))
    total_items = len(items)
    total_pages = max(1, math.ceil(total_items / safe_size)) if total_items > 0 else 0

    start = (safe_page - 1) * safe_size
    end = start + safe_size
    sliced = list(items[start:end])

    return {
        "items": sliced,
        "pagination": {
            "page": safe_page,
            "pageSize": safe_size,
            "totalItems": total_items,
            "totalPages": total_pages,
            "hasPrev": safe_page > 1 and total_items > 0,
            "hasNext": safe_page < total_pages,
        },
    }
