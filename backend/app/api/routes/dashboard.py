"""Dashboard overview and analytics."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, Database
from app.models.enums import ActionStatus, ConversationStatus
from app.schemas.accounts import AnalyticsResponse, OverviewStats
from app.schemas.actions import ConversationResponse, PaginatedConversations
import math

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=OverviewStats)
async def overview(user: CurrentUser, db: Database):
    uid = user["_id"]
    now = datetime.now(UTC)
    pending_statuses = [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]
    return OverviewStats(
        total_emails_monitored=await db.emails.count_documents({"user_id": uid}),
        critical_emails=await db.emails.count_documents(
            {"user_id": uid, "classification": "CRITICAL"}
        ),
        high_priority_emails=await db.emails.count_documents(
            {"user_id": uid, "classification": "HIGH"}
        ),
        pending_actions=await db.actions.count_documents(
            {"user_id": uid, "status": {"$in": pending_statuses}}
        ),
        upcoming_deadlines=await db.actions.count_documents(
            {
                "user_id": uid,
                "status": {"$in": pending_statuses},
                "deadline": {"$gte": now, "$lte": now + timedelta(days=14)},
            }
        ),
        overdue_actions=await db.actions.count_documents(
            {
                "user_id": uid,
                "status": {"$in": pending_statuses},
                "deadline": {"$lt": now},
            }
        ),
        unresolved_conversations=await db.conversations.count_documents(
            {
                "user_id": uid,
                "status": {"$in": [ConversationStatus.OPEN.value, ConversationStatus.WAITING.value]},
            }
        ),
        accounts_connected=await db.email_accounts.count_documents({"user_id": uid}),
    )


@router.get("/analytics", response_model=AnalyticsResponse)
async def analytics(user: CurrentUser, db: Database, days: int = Query(30, ge=7, le=90)):
    uid = user["_id"]
    since = datetime.now(UTC) - timedelta(days=days)

    # Email volume by day
    volume_pipeline = [
        {"$match": {"user_id": uid, "received_at": {"$gte": since}}},
        {
            "$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$received_at"}},
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    email_volume = [
        {"date": d["_id"], "count": d["count"]}
        async for d in db.emails.aggregate(volume_pipeline)
    ]

    priority_pipeline = [
        {"$match": {"user_id": uid, "classification": {"$ne": None}}},
        {"$group": {"_id": "$classification", "count": {"$sum": 1}}},
    ]
    priority_distribution = [
        {"name": d["_id"], "value": d["count"]}
        async for d in db.emails.aggregate(priority_pipeline)
    ]

    actions_pipeline = [
        {"$match": {"user_id": uid}},
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ]
    actions_by_status = [
        {"name": d["_id"], "value": d["count"]}
        async for d in db.actions.aggregate(actions_pipeline)
    ]

    sender_pipeline = [
        {"$match": {"user_id": uid, "priority_score": {"$gte": 45}}},
        {"$group": {"_id": "$sender.email", "count": {"$sum": 1}, "avg_priority": {"$avg": "$priority_score"}}},
        {"$sort": {"avg_priority": -1}},
        {"$limit": 10},
    ]
    sender_importance = [
        {"sender": d["_id"], "count": d["count"], "avg_priority": round(d["avg_priority"] or 0, 1)}
        async for d in db.emails.aggregate(sender_pipeline)
    ]

    category_distribution = priority_distribution

    completion_pipeline = [
        {
            "$match": {
                "user_id": uid,
                "status": ActionStatus.COMPLETED.value,
                "completed_at": {"$gte": since},
            }
        },
        {
            "$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$completed_at"}},
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    action_completion_trends = [
        {"date": d["_id"], "count": d["count"]}
        async for d in db.actions.aggregate(completion_pipeline)
    ]

    return AnalyticsResponse(
        email_volume=email_volume,
        priority_distribution=priority_distribution,
        actions_by_status=actions_by_status,
        sender_importance=sender_importance,
        category_distribution=category_distribution,
        action_completion_trends=action_completion_trends,
    )


@router.get("/conversations", response_model=PaginatedConversations)
async def list_conversations(
    user: CurrentUser,
    db: Database,
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    query: dict[str, Any] = {"user_id": user["_id"]}
    if status_filter:
        query["status"] = status_filter
    total = await db.conversations.count_documents(query)
    skip = (page - 1) * page_size
    cursor = (
        db.conversations.find(query)
        .sort("latest_activity", -1)
        .skip(skip)
        .limit(page_size)
    )
    items = []
    async for c in cursor:
        items.append(
            ConversationResponse(
                id=str(c["_id"]),
                account_id=str(c["account_id"]),
                provider_thread_id=c["provider_thread_id"],
                email_ids=c.get("email_ids") or [],
                participants=c.get("participants") or [],
                summary=c.get("summary"),
                original_request=c.get("original_request"),
                latest_development=c.get("latest_development"),
                outstanding_actions=c.get("outstanding_actions") or [],
                deadline=c.get("deadline"),
                latest_activity=c["latest_activity"],
                priority=c.get("priority") or 0,
                status=c.get("status", ConversationStatus.OPEN),
                email_count=len(c.get("email_ids") or []),
            )
        )
    return PaginatedConversations(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )
