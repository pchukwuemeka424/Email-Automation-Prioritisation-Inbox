"""Workspace, invites, and membership."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import audit_log


async def get_active_membership(
    db: AsyncIOMotorDatabase, user_id: ObjectId
) -> dict[str, Any] | None:
    return await db.workspace_members.find_one({"user_id": user_id, "status": "active"})


async def ensure_exec_workspace(
    db: AsyncIOMotorDatabase, user: dict[str, Any]
) -> dict[str, Any]:
    existing = await get_active_membership(db, user["_id"])
    if existing:
        workspace = await db.workspaces.find_one({"_id": existing["workspace_id"]})
        if workspace:
            return workspace

    now = datetime.now(UTC)
    workspace = {
        "owner_user_id": user["_id"],
        "name": f"{user.get('full_name') or 'Executive'} workspace",
        "share_full_body": False,
        "created_at": now,
        "updated_at": now,
    }
    result = await db.workspaces.insert_one(workspace)
    workspace["_id"] = result.inserted_id
    await db.workspace_members.insert_one(
        {
            "workspace_id": workspace["_id"],
            "user_id": user["_id"],
            "email": user["email"],
            "role": "exec",
            "status": "active",
            "created_at": now,
            "updated_at": now,
        }
    )
    return workspace


def _invite_code() -> str:
    return secrets.token_urlsafe(12)


async def create_invite(
    db: AsyncIOMotorDatabase,
    *,
    workspace: dict[str, Any],
    exec_user: dict[str, Any],
    email: str,
) -> dict[str, Any]:
    email = email.lower().strip()
    if email == (exec_user.get("email") or "").lower():
        raise ValueError("You cannot invite yourself")

    invited = await db.users.find_one({"email": email})
    if invited:
        membership = await get_active_membership(db, invited["_id"])
        if membership:
            raise ValueError("That person already belongs to a workspace")

    now = datetime.now(UTC)
    existing = await db.workspace_invites.find_one(
        {
            "workspace_id": workspace["_id"],
            "email": email,
            "status": "pending",
        }
    )
    if existing and existing.get("expires_at") and existing["expires_at"] > now:
        return existing

    doc = {
        "workspace_id": workspace["_id"],
        "email": email,
        "invite_code": _invite_code(),
        "invited_by": exec_user["_id"],
        "status": "pending",
        "expires_at": now + timedelta(days=14),
        "created_at": now,
        "updated_at": now,
    }
    result = await db.workspace_invites.insert_one(doc)
    doc["_id"] = result.inserted_id
    await audit_log(
        db,
        user_id=str(exec_user["_id"]),
        operation="workspace_invite",
        resource="workspace",
        outcome="success",
        metadata={"email": email, "workspace_id": str(workspace["_id"])},
    )
    return doc


async def accept_invite(
    db: AsyncIOMotorDatabase,
    *,
    user: dict[str, Any],
    code: str,
) -> dict[str, Any]:
    invite = await db.workspace_invites.find_one(
        {"invite_code": code.strip(), "status": "pending"}
    )
    if not invite:
        raise ValueError("Invite not found or already used")
    if invite.get("expires_at") and invite["expires_at"] < datetime.now(UTC):
        await db.workspace_invites.update_one(
            {"_id": invite["_id"]}, {"$set": {"status": "expired"}}
        )
        raise ValueError("Invite has expired")
    if (user.get("email") or "").lower() != invite["email"]:
        raise ValueError("Sign in with the invited email address to accept")

    existing = await get_active_membership(db, user["_id"])
    if existing and existing.get("workspace_id") != invite["workspace_id"]:
        raise ValueError("You already belong to another workspace")

    now = datetime.now(UTC)
    await db.workspace_members.update_one(
        {"workspace_id": invite["workspace_id"], "user_id": user["_id"]},
        {
            "$set": {
                "workspace_id": invite["workspace_id"],
                "user_id": user["_id"],
                "email": user["email"],
                "role": "assistant",
                "status": "active",
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )
    await db.workspace_invites.update_one(
        {"_id": invite["_id"]},
        {"$set": {"status": "accepted", "accepted_at": now, "updated_at": now}},
    )
    workspace = await db.workspaces.find_one({"_id": invite["workspace_id"]})
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="workspace_invite_accept",
        resource="workspace",
        outcome="success",
        metadata={"workspace_id": str(invite["workspace_id"])},
    )
    return workspace or {}


async def revoke_member(
    db: AsyncIOMotorDatabase,
    *,
    workspace: dict[str, Any],
    exec_user: dict[str, Any],
    member_id: str,
) -> None:
    if not ObjectId.is_valid(member_id):
        raise ValueError("Invalid member id")
    member = await db.workspace_members.find_one(
        {"_id": ObjectId(member_id), "workspace_id": workspace["_id"]}
    )
    if not member:
        raise ValueError("Member not found")
    if member.get("role") == "exec":
        raise ValueError("The executive membership cannot be revoked")
    await db.workspace_members.update_one(
        {"_id": member["_id"]},
        {"$set": {"status": "revoked", "updated_at": datetime.now(UTC)}},
    )
    await audit_log(
        db,
        user_id=str(exec_user["_id"]),
        operation="workspace_member_revoke",
        resource="workspace",
        outcome="success",
        metadata={
            "workspace_id": str(workspace["_id"]),
            "member_user_id": str(member.get("user_id")),
        },
    )


async def workspace_payload(
    db: AsyncIOMotorDatabase, user: dict[str, Any]
) -> dict[str, Any]:
    membership = await get_active_membership(db, user["_id"])
    workspace = None
    role = None
    if membership:
        workspace = await db.workspaces.find_one({"_id": membership["workspace_id"]})
        role = membership.get("role")
    elif True:
        # Personal exec accounts get a workspace the first time they open Team.
        workspace = await ensure_exec_workspace(db, user)
        role = "exec"

    members = []
    invites = []
    if workspace:
        async for m in db.workspace_members.find(
            {"workspace_id": workspace["_id"], "status": {"$in": ["active", "pending"]}}
        ):
            members.append(
                {
                    "id": str(m["_id"]),
                    "user_id": str(m["user_id"]) if m.get("user_id") else None,
                    "email": m.get("email"),
                    "role": m.get("role"),
                    "status": m.get("status"),
                }
            )
        if role == "exec":
            async for inv in db.workspace_invites.find(
                {"workspace_id": workspace["_id"], "status": "pending"}
            ):
                invites.append(
                    {
                        "id": str(inv["_id"]),
                        "email": inv.get("email"),
                        "invite_code": inv.get("invite_code"),
                        "expires_at": inv.get("expires_at"),
                    }
                )

    return {
        "id": str(workspace["_id"]) if workspace else None,
        "name": workspace.get("name") if workspace else None,
        "role": role,
        "share_full_body": bool(workspace.get("share_full_body")) if workspace else False,
        "owner_user_id": str(workspace["owner_user_id"]) if workspace else str(user["_id"]),
        "members": members,
        "invites": invites,
    }
