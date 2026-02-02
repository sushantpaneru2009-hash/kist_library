from django.contrib import admin
from django.urls import path, include
from rest_framework import routers
from accounts.views import UserViewSet, LoginView, LogoutView
from library.views import MemberViewSet, BookViewSet, BorrowTransactionViewSet, fines_summary
from rest_framework_simplejwt.views import TokenRefreshView

router = routers.DefaultRouter()
router.register(r"users", UserViewSet, basename="user")
router.register(r"members", MemberViewSet, basename="member")
router.register(r"books", BookViewSet, basename="book")
router.register(r"transactions", BorrowTransactionViewSet, basename="transaction")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(router.urls)),
    path("api/auth/login/", LoginView.as_view(), name="token_obtain_pair"),
    path("api/auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/logout/", LogoutView.as_view(), name="token_logout"),
    path("api/fines/summary/", fines_summary, name="fines_summary"),
]
