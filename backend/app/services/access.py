"""Workspace-aware access scope for mailbox intelligence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase


@dataclass
class AccessScope:
    viewer: dict[str, Any]
    owner_id: ObjectId
    workspace: dict[str, Any] | None
    workspace_role: str | None
    can_view_body: bool
    is_assistant: bool
    is_exec: bool

    @property
    def owner_query(self) -> dict[str, Any]:
        return {"user_id": self.owner_id}

    @property
    def viewer_id(self) -> ObjectId:
        return self.viewer["_id"]


async def resolve_access(db: AsyncIOMotorDatabase, user: dict[str, Any]) -> AccessScope:
    member = await db.workspace_members.find_one(
        {"user_id": user["_id"], "status": "active"}
    )
    if not member:
        return AccessScope(
            viewer=user,
            owner_id=user["_id"],
            workspace=None,
            workspace_role=None,
            can_view_body=True,
            is_assistant=False,
            is_exec=False,
        )

    workspace = await db.workspaces.find_one({"_id": member["workspace_id"]})
    if not workspace:
        return AccessScope(
            viewer=user,
            owner_id=user["_id"],
            workspace=None,
            workspace_role=None,
            can_view_body=True,
            is_assistant=False,
            is_exec=False,
        )

    role = member.get("role") or "exec"
    if role == "assistant":
        return AccessScope(
            viewer=user,
            owner_id=workspace["owner_user_id"],
            workspace=workspace,
            workspace_role="assistant",
            can_view_body=bool(workspace.get("share_full_body")),
            is_assistant=True,
            is_exec=False,
        )

    return AccessScope(
        viewer=user,
        owner_id=user["_id"],
        workspace=workspace,
        workspace_role="exec",
        can_view_body=True,
        is_assistant=False,
        is_exec=True,
    )


def require_mailbox_owner(scope: AccessScope) -> None:
    from fastapi import HTTPException

    if scope.is_assistant:
        raise HTTPException(403, detail="Only the executive can manage connected mailboxes")


async def owner_preferences(db: AsyncIOMotorDatabase, scope: AccessScope) -> dict[str, Any]:
    if scope.owner_id == scope.viewer_id:
        return scope.viewer
    owner = await db.users.find_one({"_id": scope.owner_id})
    return owner or scope.viewer
