from .models import Notification


def admin_notifications(request):
    user = request.user
    if not user.is_authenticated or not (
        user.is_superuser or user.is_staff or getattr(user, "role", None) == "admin"
    ):
        return {"admin_notifications": (), "unread_notification_count": 0}

    notifications = (
        Notification.objects.filter(recipient=user)
        .select_related("complaint", "complaint__user")
        .order_by("-created_at")[:5]
    )
    unread_count = Notification.objects.filter(recipient=user, is_read=False).count()
    return {
        "admin_notifications": notifications,
        "unread_notification_count": unread_count,
    }
