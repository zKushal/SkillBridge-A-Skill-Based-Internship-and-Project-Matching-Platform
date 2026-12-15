from sqlalchemy import exists, select

from app.models.auth import Role, User, UserRole


def role_filter(role_name: str):
    """SQL condition: the user (User.id) has the given platform role."""
    return exists(select(UserRole.user_id).join(Role, Role.id == UserRole.role_id)
                  .where(UserRole.user_id == User.id, Role.name == role_name))
