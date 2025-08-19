# views.py
from datetime import timedelta
import random

from django.utils import timezone
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.conf import settings
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import login, logout as django_logout, get_user_model

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework.decorators import api_view
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .models import EmailOTP
from .serializers import RequestOTPSerializer, VerifyOTPSerializer, MeSerializer, MeUpdateSerializer
from .utils import generate_otp, new_expiry, send_otp_email


# ==========================================
# SETTINGS
# ==========================================
MAX_EMAIL_PER_HOUR = 3        
MAX_IP_PER_HOUR = 10          
MAX_FAILED_ATTEMPTS = 5       
LOCK_MINUTES = 30

User = get_user_model()


# ==========================================
# HELPERS
# ==========================================
def _client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    return xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR", "unknown")


def _hit_counter(key: str, limit: int, window_seconds: int = 3600) -> bool:
    """Rate limiter using cache"""
    current = cache.get(key, 0)
    if current == 0:
        cache.set(key, 1, timeout=window_seconds)
        return True
    if current < limit:
        cache.incr(key)
        return True
    return False


# ==========================================
# API VIEWS
# ==========================================
class RequestOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        ser = RequestOTPSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].lower()
        ip = _client_ip(request)

        # Throttling
        if not _hit_counter(f"otp_email_hour:{email}", MAX_EMAIL_PER_HOUR):
            return Response({"detail": "If the email is valid, an OTP has been sent."})
        if not _hit_counter(f"otp_ip_hour:{ip}", MAX_IP_PER_HOUR):
            return Response({"detail": "If the email is valid, an OTP has been sent."})

        # Reuse or create OTP
        otp_obj = EmailOTP.objects.filter(
            email=email, used=False, expires_at__gt=timezone.now()
        ).order_by("-created_at").first()

        if otp_obj:
            otp_obj.sent_count += 1
            otp_obj.save(update_fields=["sent_count"])
            code = otp_obj.code
        else:
            code = generate_otp()
            otp_obj = EmailOTP.objects.create(email=email, code=code, expires_at=new_expiry())

        send_otp_email(email, code)
        return Response({"detail": "If the email is valid, an OTP has been sent."})


class VerifyOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        ser = VerifyOTPSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].lower()
        code = ser.validated_data["otp"]

        otp_qs = EmailOTP.objects.select_for_update().filter(email=email, code=code).order_by("-created_at")

        if not otp_qs.exists():
            latest = EmailOTP.objects.filter(email=email).order_by("-created_at").first()
            if latest:
                latest.attempts += 1
                if latest.attempts >= MAX_FAILED_ATTEMPTS:
                    latest.locked_until = timezone.now() + timedelta(minutes=LOCK_MINUTES)
                latest.save(update_fields=["attempts", "locked_until"])
            return Response({"detail": "Invalid OTP or expired."}, status=status.HTTP_400_BAD_REQUEST)

        otp = otp_qs.first()

        if otp.is_locked():
            return Response({"detail": "Too many attempts. Try later."}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        if otp.used or otp.is_expired():
            return Response({"detail": "Invalid OTP or expired."}, status=status.HTTP_400_BAD_REQUEST)
        otp.used = True
        otp.attempts = 0
        otp.locked_until = None
        otp.save(update_fields=["used", "attempts", "locked_until"])

        user, _ = User.objects.get_or_create(email=email, defaults={"username": email.split("@")[0]})
        refresh = RefreshToken.for_user(user)

        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh)
        }, status=status.HTTP_200_OK)


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        token_str = request.data.get("refresh")
        if not token_str:
            return Response({"detail": "Refresh token required"}, status=400)
        try:
            token = RefreshToken(token_str)
            token.blacklist()
        except Exception:
            pass
        return Response({"detail": "Logged out."})


class MeView(APIView):
    def get(self, request):
        return Response(MeSerializer(request.user).data)

    def patch(self, request):
        ser = MeUpdateSerializer(request.user, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(MeSerializer(request.user).data)


# ==========================================
# UI VIEWS
# ==========================================
def login_page(request):
    return render(request, "otp_auth/login.html")


def verify_page(request):
    return render(request, "otp_auth/verify.html")


def profile_page(request):
    return render(request, "otp_auth/profile.html")


def request_otp_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        if not email:
            messages.error(request, "Please enter a valid email.")
            return redirect("login_page")

        ip = _client_ip(request)
        if not _hit_counter(f"otp_email_hour:{email}", MAX_EMAIL_PER_HOUR):
            messages.info(request, "If the email is valid, an OTP has been sent.")
            return redirect("login_page")
        if not _hit_counter(f"otp_ip_hour:{ip}", MAX_IP_PER_HOUR):
            messages.info(request, "If the email is valid, an OTP has been sent.")
            return redirect("login_page")

        otp_obj = EmailOTP.objects.filter(
            email=email, used=False, expires_at__gt=timezone.now()
        ).order_by("-created_at").first()

        if otp_obj:
            otp_obj.sent_count += 1
            otp_obj.save(update_fields=["sent_count"])
            code = otp_obj.code
        else:
            code = generate_otp()
            otp_obj = EmailOTP.objects.create(email=email, code=code, expires_at=new_expiry())

        send_otp_email(email, code)
        messages.success(request, "OTP has been sent to your email.")
        return render(request, "otp_auth/verify.html", {"email": email})

    return redirect("login_page")


def verify_otp_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        otp = request.POST.get("otp")

        otp_obj = EmailOTP.objects.filter(
            email=email, code=otp, used=False, expires_at__gt=timezone.now()
        ).order_by("-created_at").first()

        if otp_obj:
            otp_obj.used = True
            otp_obj.save(update_fields=["used"])
            user, _ = User.objects.get_or_create(email=email)
            login(request, user)
            messages.success(request, "Login successful.")
            return redirect("profile_page")

        messages.error(request, "Invalid or expired OTP. Try again.")
        return render(request, "otp_auth/verify.html", {"email": email})

    return redirect("login_page")


def logout_view(request):
    if request.method == "POST":
        django_logout(request)
        messages.success(request, "You have been logged out.")
        return redirect("login_page")
    return redirect("profile_page")
