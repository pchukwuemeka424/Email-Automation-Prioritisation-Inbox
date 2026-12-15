"""In-app notification history."""

import math
from typing import Any

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, Database

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    user: CurrentUser,
    db: Database,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    query: dict[str, Any] = {"user_id": user["_id"]}
    total = await db.notifications.count_documents(query)
    skip = (page - 1) * page_size
    items = []
    cursor = (
        db.notifications.find(query)
        .sort("created_at", -1)
        .skip(skip)
        .limit(page_size)
    )
    async for n in cursor:
        items.append(
            {
                "id": str(n["_id"]),
                "notification_type": n.get("notification_type"),
                "channel": n.get("channel"),
                "delivery_status": n.get("delivery_status"),
                "scheduled_at": n.get("scheduled_at"),
                "sent_at": n.get("sent_at"),
                "payload": n.get("payload"),
                "created_at": n.get("created_at"),
            }
        )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, math.ceil(total / page_size)) if total else 1,
    }
