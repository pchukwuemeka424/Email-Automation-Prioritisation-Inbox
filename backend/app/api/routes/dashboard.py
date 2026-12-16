"""Dashboard overview and analytics."""

import math
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CurrentUser, Database, audit_log
from app.core.field_crypto import decrypt_email_doc, decrypt_field
from app.models.enums import ActionStatus, ConversationStatus
from app.schemas.accounts import AnalyticsResponse, OverviewStats
from app.schemas.actions import (
    ConversationResponse,
    ConversationUpdateRequest,
    PaginatedConversations,
)
from app.services.access import resolve_access
from app.services.ai_service import generate_daily_briefing

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

_OPEN = [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]


def _conversation_item(c: dict[str, Any]) -> ConversationResponse:
    return ConversationResponse(
        id=str(c["_id"]),
        account_id=str(c["account_id"]),
        provider_thread_id=c["provider_thread_id"],
        email_ids=[str(eid) for eid in (c.get("email_ids") or [])],
        participants=c.get("participants") or [],
        summary=decrypt_field(c.get("summary")) if isinstance(c.get("summary"), str) else c.get("summary"),
        original_request=c.get("original_request"),
        latest_development=c.get("latest_development"),
        outstanding_actions=c.get("outstanding_actions") or [],
        deadline=c.get("deadline"),
        latest_activity=c["latest_activity"],
        priority=c.get("priority") or 0,
        status=c.get("status", ConversationStatus.OPEN),
        email_count=len(c.get("email_ids") or []),
        waiting_on=c.get("waiting_on"),
        suggested_status=c.get("suggested_status"),
    )


@router.get("/overview", response_model=OverviewStats)
async def overview(user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    uid = scope.owner_id
    now = datetime.now(UTC)
    return OverviewStats(
        total_emails_monitored=await db.emails.count_documents({"user_id": uid}),
        critical_emails=await db.emails.count_documents(
            {"user_id": uid, "classification": "CRITICAL"}
        ),
        high_priority_emails=await db.emails.count_documents(
            {"user_id": uid, "classification": "HIGH"}
        ),
        pending_actions=await db.actions.count_documents(
            {"user_id": uid, "status": {"$in": _OPEN}}
        ),
        upcoming_deadlines=await db.emails.count_documents(
            {
                "user_id": uid,
                "nearest_deadline": {"$gte": now, "$lte": now + timedelta(days=30)},
            }
        ),
        overdue_actions=await db.actions.count_documents(
            {
                "user_id": uid,
                "status": {"$in": _OPEN},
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


@router.get("/home")
async def dashboard_home(user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    uid = scope.owner_id
    now = datetime.now(UTC)
    since = now - timedelta(hours=24)
    stats = await overview(user, db)
    highlights: list[str] = []
    top_actions = await db.actions.find(
        {"user_id": uid, "status": {"$in": _OPEN}}
    ).sort([("deadline", 1), ("priority", -1)]).limit(8).to_list(8)
    for action in top_actions:
        due = action.get("deadline")
        label = action.get("description") or action.get("subject") or "Action"
        highlights.append(f"{label}" + (f" — due {due}" if due else ""))
    brief = await generate_daily_briefing(
        {
            "total_emails_monitored": stats.total_emails_monitored,
            "critical_emails": stats.critical_emails,
            "high_priority_emails": stats.high_priority_emails,
            "medium_emails": 0,
            "low_emails": 0,
            "unimportant_emails": 0,
            "pending_actions": stats.pending_actions,
            "upcoming_deadlines": stats.upcoming_deadlines,
            "overdue_actions": stats.overdue_actions,
        },
        highlights,
    )
    critical = []
    async for e in db.emails.find(
        {"user_id": uid, "classification": "CRITICAL"}
    ).sort("received_at", -1).limit(8):
        e = decrypt_email_doc(e) or e
        critical.append(
            {
                "id": str(e["_id"]),
                "subject": e.get("subject"),
                "sender": e.get("sender"),
                "ai_summary": e.get("ai_summary"),
                "priority_score": e.get("priority_score"),
            }
        )
    waiting_on_me = []
    async for c in db.conversations.find(
        {"user_id": uid, "waiting_on": "exec", "status": ConversationStatus.WAITING.value}
    ).sort("latest_activity", -1).limit(8):
        waiting_on_me.append(_conversation_item(c).model_dump())
    queue = []
    for action in top_actions:
        queue.append(
            {
                "id": str(action["_id"]),
                "email_id": str(action.get("email_id")),
                "action_type": action.get("action_type"),
                "description": action.get("description"),
                "subject": action.get("subject"),
                "deadline": action.get("deadline"),
                "priority": action.get("priority"),
                "status": action.get("status"),
            }
        )
    overdue = await db.actions.find(
        {"user_id": uid, "status": {"$in": _OPEN}, "deadline": {"$lt": now}}
    ).sort("deadline", 1).limit(8).to_list(8)
    return {
        "role": scope.workspace_role or "exec",
        "is_assistant": scope.is_assistant,
        "brief": brief,
        "stats": stats.model_dump(),
        "critical": critical,
        "waiting_on_me": waiting_on_me,
        "queue": queue,
        "overdue": [
            {
                "id": str(a["_id"]),
                "email_id": str(a.get("email_id")),
                "description": a.get("description"),
                "deadline": a.get("deadline"),
                "action_type": a.get("action_type"),
            }
            for a in overdue
        ],
        "received_since": since,
    }


@router.get("/obligations")
async def obligation_board(
    user: CurrentUser,
    db: Database,
    days: int = Query(7, ge=1, le=30),
):
    scope = await resolve_access(db, user)
    uid = scope.owner_id
    now = datetime.now(UTC)
    horizon = now + timedelta(days=days)
    overdue = []
    upcoming = []
    async for a in db.actions.find(
        {
            "user_id": uid,
            "status": {"$in": _OPEN},
            "deadline": {"$ne": None, "$lte": horizon},
        }
    ).sort("deadline", 1).limit(80):
        item = {
            "id": str(a["_id"]),
            "email_id": str(a.get("email_id")),
            "description": a.get("description"),
            "subject": a.get("subject"),
            "deadline": a.get("deadline"),
            "deadline_verified": bool(a.get("deadline_verified")),
            "action_type": a.get("action_type"),
            "priority": a.get("priority"),
        }
        if a.get("deadline") and a["deadline"] < now:
            overdue.append(item)
        else:
            upcoming.append(item)
    waiting_exec = [
        _conversation_item(c).model_dump()
        async for c in db.conversations.find(
            {"user_id": uid, "waiting_on": "exec"}
        ).sort("latest_activity", -1).limit(25)
    ]
    waiting_them = [
        _conversation_item(c).model_dump()
        async for c in db.conversations.find(
            {"user_id": uid, "waiting_on": "counterpart"}
        ).sort("latest_activity", -1).limit(25)
    ]
    return {
        "days": days,
        "overdue": overdue,
        "upcoming": upcoming,
        "waiting_on_exec": waiting_exec,
        "waiting_on_counterpart": waiting_them,
    }


@router.get("/analytics", response_model=AnalyticsResponse)
async def analytics(user: CurrentUser, db: Database, days: int = Query(30, ge=7, le=90)):
    scope = await resolve_access(db, user)
    uid = scope.owner_id
    since = datetime.now(UTC) - timedelta(days=days)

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
    waiting_on: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    scope = await resolve_access(db, user)
    query: dict[str, Any] = {**scope.owner_query}
    if status_filter:
        query["status"] = status_filter
    if waiting_on:
        query["waiting_on"] = waiting_on
    total = await db.conversations.count_documents(query)
    skip = (page - 1) * page_size
    cursor = (
        db.conversations.find(query)
        .sort("latest_activity", -1)
        .skip(skip)
        .limit(page_size)
    )
    items = [_conversation_item(c) async for c in cursor]
    return PaginatedConversations(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: str,
    data: ConversationUpdateRequest,
    user: CurrentUser,
    db: Database,
):
    if not ObjectId.is_valid(conversation_id):
        raise HTTPException(400, detail="Invalid conversation id")
    scope = await resolve_access(db, user)
    conv = await db.conversations.find_one(
        {"_id": ObjectId(conversation_id), **scope.owner_query}
    )
    if not conv:
        raise HTTPException(404, detail="Conversation not found")
    updates: dict[str, Any] = {
        "status": data.status.value,
        "updated_at": datetime.now(UTC),
    }
    if data.status == ConversationStatus.RESOLVED:
        updates["suggested_status"] = None
        updates["waiting_on"] = None
    await db.conversations.update_one({"_id": conv["_id"]}, {"$set": updates})
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="update_conversation",
        resource="conversation",
        outcome="success",
        metadata={
            "conversation_id": conversation_id,
            "status": data.status.value,
            "owner_user_id": str(scope.owner_id),
            "mailbox_modified": False,
        },
    )
    refreshed = await db.conversations.find_one({"_id": conv["_id"]})
    return _conversation_item(refreshed or conv)


@router.get("/search")
async def dashboard_search(
    user: CurrentUser,
    db: Database,
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(20, ge=1, le=50),
):
    """Cross-search emails and actions for the header search."""
    scope = await resolve_access(db, user)
    pattern = q.strip().lower()
    emails = []
    async for raw in db.emails.find(scope.owner_query).sort("received_at", -1).limit(300):
        e = decrypt_email_doc(raw) or raw
        blob = " ".join(
            [
                str(e.get("subject") or ""),
                str(e.get("snippet") or ""),
                str((e.get("sender") or {}).get("email") or ""),
                str((e.get("sender") or {}).get("name") or ""),
                str(e.get("ai_summary") or ""),
                str(e.get("body_text") or "") if scope.can_view_body else "",
            ]
        ).lower()
        if pattern in blob:
            emails.append(e)
        if len(emails) >= limit:
            break
    actions = await db.actions.find(
        {
            **scope.owner_query,
            "$or": [
                {"description": {"$regex": q.strip(), "$options": "i"}},
                {"subject": {"$regex": q.strip(), "$options": "i"}},
                {"sender": {"$regex": q.strip(), "$options": "i"}},
            ],
        }
    ).sort("priority", -1).limit(limit).to_list(limit)
    return {
        "query": q,
        "emails": [
            {
                "id": str(e["_id"]),
                "subject": e.get("subject"),
                "sender": e.get("sender"),
                "priority_score": e.get("priority_score"),
                "classification": e.get("classification"),
                "received_at": e.get("received_at"),
                "ai_summary": e.get("ai_summary"),
            }
            for e in emails
        ],
        "actions": [
            {
                "id": str(a["_id"]),
                "email_id": str(a.get("email_id")),
                "description": a.get("description"),
                "subject": a.get("subject"),
                "status": a.get("status"),
                "priority": a.get("priority"),
                "deadline": a.get("deadline"),
            }
            for a in actions
        ],
    }
