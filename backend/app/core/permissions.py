from fastapi import Depends, HTTPException, status

from app.models.entities import User
from app.routes.auth import get_current_user


def require_roles(*allowed_roles: str):
    def role_dependency(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return current_user

    return role_dependency


require_admin = require_roles("admin")
require_project_manager = require_roles("project_manager")
require_developer = require_roles("developer")

require_admin_or_manager = require_roles(
    "admin",
    "project_manager",
)