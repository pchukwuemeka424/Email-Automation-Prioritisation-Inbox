"""User settings and preferences."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException

from app.api.deps import CurrentUser, Database, audit_log
from app.schemas.accounts import UserPreferencesResponse, UserPreferencesUpdate
from app.services.access import owner_preferences, resolve_access
from app.services.auth_service import DEFAULT_PREFERENCES

router = APIRouter(prefix="/settings", tags=["settings"])


def _prefs_response(user: dict) -> UserPreferencesResponse:
    prefs = {**DEFAULT_PREFERENCES, **(user.get("preferences") or {})}
    return UserPreferencesResponse(
        timezone=user.get("timezone") or "UTC",
        monitoring_frequency_seconds=prefs["monitoring_frequency_seconds"],
        priority_thresholds=prefs["priority_thresholds"],
        notifications=prefs["notifications"],
        important_senders=prefs.get("important_senders") or [],
        trusted_organisations=prefs.get("trusted_organisations") or [],
        ignored_senders=prefs.get("ignored_senders") or [],
        ai_provider=prefs["ai_provider"],
        ai_model=prefs["ai_model"],
        data_retention_days=prefs["data_retention_days"],
        privacy_local_ai_preferred=prefs["privacy_local_ai_preferred"],
        important_only=bool(prefs.get("important_only", True)),
    )


@router.get("/preferences", response_model=UserPreferencesResponse)
async def get_preferences(user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    owner = await owner_preferences(db, scope)
    return _prefs_response(owner)


@router.patch("/preferences", response_model=UserPreferencesResponse)
async def update_preferences(
    data: UserPreferencesUpdate,
    user: CurrentUser,
    db: Database,
):
    scope = await resolve_access(db, user)
    if scope.is_assistant:
        raise HTTPException(403, detail="Only the executive can change mailbox preferences")
    prefs = {**DEFAULT_PREFERENCES, **(user.get("preferences") or {})}
    updates: dict = {"updated_at": datetime.now(UTC)}

    if data.timezone is not None:
        updates["timezone"] = data.timezone
    payload = data.model_dump(exclude_unset=True, exclude={"timezone"})
    for key, value in payload.items():
        if value is not None:
            if key == "notifications" and isinstance(value, dict):
                prefs["notifications"] = {**prefs.get("notifications", {}), **value}
            else:
                prefs[key] = value
    updates["preferences"] = prefs

    await db.users.update_one({"_id": user["_id"]}, {"$set": updates})
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="update_preferences",
        resource="user",
        outcome="success",
    )
    user = await db.users.find_one({"_id": user["_id"]})
    return _prefs_response(user)  # type: ignore[arg-type]
