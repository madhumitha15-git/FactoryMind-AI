import math
from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session


def paginate_query(
    db: Session,
    stmt: Any,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """Execute a paginated SQLAlchemy 2.0 select statement."""
    page = max(1, page)
    page_size = min(max(1, page_size), 100)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int(db.execute(count_stmt).scalar_one() or 0)
    pages = max(1, math.ceil(total / page_size))

    items: Sequence[Any] = (
        db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).scalars().all()
    )
    return {
        "items": list(items),
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
    }
