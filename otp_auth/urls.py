from django.urls import path
from . import views

urlpatterns = [
    # UI Endpoints
    path("", views.login_page, name="login_page"),
    path("request-otp/", views.request_otp_view, name="request_otp"),
    path("verify-otp/", views.verify_otp_view, name="verify_otp"),
    path("profile/", views.profile_page, name="profile_page"),
    path("logout/", views.logout_view, name="logout"),

    # API Endpoints
    path("api/request-otp/", views.RequestOTPView.as_view(), name="api_request_otp"),
    path("api/verify-otp/", views.VerifyOTPView.as_view(), name="api_verify_otp"),
    path("api/refresh-token/", views.RefreshView.as_view(), name="refresh_token"),
    path("api/me/", views.MeView.as_view(), name="me"),
]
