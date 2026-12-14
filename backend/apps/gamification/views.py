from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsStudent

from . import services
from .models import Badge, PointEvent, UserBadge


class MyGamificationView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        earned = {ub.badge_id: ub.awarded_at for ub in UserBadge.objects.filter(user=request.user)}
        for code in services.BADGES:  # make sure every badge exists so locked ones can be shown
            Badge.objects.get_or_create(code=code, defaults={"name": services.BADGES[code][0], "description": services.BADGES[code][1]})
        badges = [{"code": b.code, "name": b.name, "description": b.description, "earned": b.id in earned, "awarded_at": earned.get(b.id)} for b in Badge.objects.order_by("id")]
        history = PointEvent.objects.filter(user=request.user)[:30]
        return Response({"points": services.total_points(request.user), "rank": services.rank_of(request.user), "badges": badges,
                         "history": [{"reason": e.reason, "points": e.points, "created_at": e.created_at} for e in history]})


class LeaderboardView(APIView):
    def get(self, request):
        return Response(services.leaderboard(int(request.query_params.get("limit", 10) or 10)))
