import random
from datetime import timedelta
from django.core.mail import send_mail
from django.utils import timezone

OTP_TTL_MINUTES = 10

def generate_otp() -> str:
    return f"{random.randint(0, 999999):06d}"

def new_expiry():
    return timezone.now() + timedelta(minutes=OTP_TTL_MINUTES)

from django.conf import settings

def send_otp_email(email: str, code: str):
    subject = "Your Login OTP"
    message = f"Your OTP is: {code}\nIt expires in 10 minutes."
    send_mail(
        subject,
        message,
        "MyApp Support <support@mydomain.com>",  
        [email],
        fail_silently=False,
    )
