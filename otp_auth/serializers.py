from rest_framework import serializers
from .models import User

class RequestOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()

class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(min_length=6, max_length=6)

class MeSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("email", "name", "grade", "roll_no", "created_at")
        read_only_fields = ("email", "created_at")

class MeUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("name", "grade", "roll_no")
