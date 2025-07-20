from rest_framework import serializers
from .models import Transaction

class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = '__all__'

    # def validate(self, data):
    #     # Add any custom validation logic here if needed
    #     return data

    # def create(self, validated_data):
    #     # Custom create logic if needed
    #     return super().create(validated_data)

    # def update(self, instance, validated_data):
    #     # Custom update logic if needed
    #     return super().update(instance, validated_data)