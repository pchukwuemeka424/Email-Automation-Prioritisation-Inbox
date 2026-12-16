"""Workspace, invites, team, and activity viewer."""

from datetime import UTC, datetime

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field

from app.api.deps import CurrentUser, Database, audit_log
from app.services.access import resolve_access
from app.services import workspace_service

router = APIRouter(prefix="/workspace", tags=["workspace"])


class InviteRequest(BaseModel):
    email: EmailStr


class AcceptInviteRequest(BaseModel):
    code: str = Field(min_length=6, max_length=80)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    share_full_body: bool | None = None


@router.get("")
async def get_workspace(user: CurrentUser, db: Database):
    return await workspace_service.workspace_payload(db, user)


@router.patch("")
async def update_workspace(data: WorkspaceUpdate, user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    if scope.is_assistant:
        raise HTTPException(403, detail="Only the executive can change workspace settings")
    workspace = await workspace_service.ensure_exec_workspace(db, user)
    updates: dict = {"updated_at": datetime.now(UTC)}
    if data.name is not None:
        updates["name"] = data.name.strip()
    if data.share_full_body is not None:
        updates["share_full_body"] = data.share_full_body
    await db.workspaces.update_one({"_id": workspace["_id"]}, {"$set": updates})
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="workspace_update",
        resource="workspace",
        outcome="success",
        metadata={"share_full_body": data.share_full_body},
    )
    return await workspace_service.workspace_payload(db, user)


@router.post("/invites")
async def invite_assistant(data: InviteRequest, user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    if scope.is_assistant:
        raise HTTPException(403, detail="Only the executive can invite assistants")
    workspace = await workspace_service.ensure_exec_workspace(db, user)
    try:
        invite = await workspace_service.create_invite(
            db, workspace=workspace, exec_user=user, email=str(data.email)
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {
        "id": str(invite["_id"]),
        "email": invite["email"],
        "invite_code": invite["invite_code"],
        "expires_at": invite.get("expires_at"),
    }


@router.post("/invites/accept")
async def accept_invite(data: AcceptInviteRequest, user: CurrentUser, db: Database):
    try:
        await workspace_service.accept_invite(db, user=user, code=data.code)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return await workspace_service.workspace_payload(db, user)


@router.delete("/members/{member_id}")
async def revoke_member(member_id: str, user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    if scope.is_assistant or not scope.workspace:
        raise HTTPException(403, detail="Only the executive can revoke assistants")
    try:
        await workspace_service.revoke_member(
            db, workspace=scope.workspace, exec_user=user, member_id=member_id
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"message": "Assistant access revoked"}


@router.get("/activity")
async def workspace_activity(
    user: CurrentUser,
    db: Database,
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
):
    scope = await resolve_access(db, user)
    if scope.is_assistant:
        raise HTTPException(403, detail="Only the executive can view activity")
    workspace = scope.workspace or await workspace_service.ensure_exec_workspace(db, user)
    member_ids = [
        m["user_id"]
        async for m in db.workspace_members.find({"workspace_id": workspace["_id"]})
        if m.get("user_id")
    ]
    if user["_id"] not in member_ids:
        member_ids.append(user["_id"])
    query = {
        "$or": [
            {"user_id": {"$in": member_ids}},
            {"metadata.owner_user_id": str(workspace["owner_user_id"])},
        ]
    }
    total = await db.audit_logs.count_documents(query)
    skip = (page - 1) * page_size
    items = []
    cursor = db.audit_logs.find(query).sort("timestamp", -1).skip(skip).limit(page_size)
    async for row in cursor:
        actor = None
        if row.get("user_id"):
            actor = await db.users.find_one({"_id": row["user_id"]}, {"email": 1, "full_name": 1})
        items.append(
            {
                "id": str(row["_id"]),
                "operation": row.get("operation"),
                "resource": row.get("resource"),
                "outcome": row.get("outcome"),
                "timestamp": row.get("timestamp"),
                "metadata": row.get("metadata") or {},
                "actor_email": (actor or {}).get("email"),
                "actor_name": (actor or {}).get("full_name"),
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}
