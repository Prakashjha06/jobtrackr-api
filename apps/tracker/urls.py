from rest_framework.routers import DefaultRouter

from .views import ApplicationViewSet, CompanyViewSet, InterviewViewSet

app_name = "tracker"

router = DefaultRouter()
router.register("companies", CompanyViewSet, basename="company")
router.register("applications", ApplicationViewSet, basename="application")
router.register("interviews", InterviewViewSet, basename="interview")

urlpatterns = router.urls
