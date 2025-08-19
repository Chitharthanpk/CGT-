from rest_framework.permissions import BasePermission, SAFE_METHODS

class AllowAnyForAuth(BasePermission):
    def has_permission(self, request, view):
        return True
