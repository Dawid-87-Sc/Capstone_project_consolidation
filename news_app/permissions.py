"""
Custom DRF permission classes for role-based access control.

These give the API explicit, testable role checks instead of relying
only on ad-hoc `if user.role != 'x'` checks scattered through views.
"""

from rest_framework import permissions


class IsJournalist(permissions.BasePermission):
    """Allows access only to users with the journalist role."""

    message = "Only journalists may perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == 'journalist'
        )


class IsEditor(permissions.BasePermission):
    """Allows access only to users with the editor role."""

    message = "Only editors may perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == 'editor'
        )


class IsEditorOrJournalist(permissions.BasePermission):
    """Allows access to editors and journalists."""

    message = "Only editors or journalists may perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in ('editor', 'journalist')
        )


class IsOwnerJournalistOrEditor(permissions.BasePermission):
    """
    Object-level permission: editors may modify any object; a journalist
    may only modify objects they authored; readers may only read.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True

        user = request.user
        if not user or not user.is_authenticated:
            return False

        if user.role == 'editor':
            return True

        if user.role == 'journalist':
            return getattr(obj, 'author_id', None) == user.id

        return False


class ReadOnly(permissions.BasePermission):
    """Allows only safe (read) methods."""

    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS
