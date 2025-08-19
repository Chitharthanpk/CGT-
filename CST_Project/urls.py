from django.contrib import admin
from django.urls import path, include
from otp_auth import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/", include("otp_auth.urls")),
    path('', views.login_page, name='home')
]
