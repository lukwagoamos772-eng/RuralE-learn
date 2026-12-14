from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("assignments", views.AssignmentViewSet, basename="assignment")
router.register("submissions", views.SubmissionViewSet, basename="submission")
router.register("quizzes", views.QuizViewSet, basename="quiz")
router.register("questions", views.QuestionViewSet, basename="question")
router.register("attempts", views.AttemptViewSet, basename="attempt")
urlpatterns = router.urls
