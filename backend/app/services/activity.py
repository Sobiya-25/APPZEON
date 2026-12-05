from app.models.entities import ActivityLog


def log_activity(
    db,
    user_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: str = "",
):
    activity = ActivityLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
    db.add(activity)
    return activity
