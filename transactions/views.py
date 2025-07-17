from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics
from .models import Transaction
from orders.models import Order
import requests
from django.conf import settings
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from .serializers import TransactionSerializer
from rest_framework.decorators import action
from users.models import CustomerProfile
    
class TransactionInitView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        order_id = request.data.get('order_id')
        print(f"Order ID: {order_id}")
        if not order_id:
            return Response({'error': 'Order ID is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            order = Order.objects.get(id=order_id)
            print(f"Order found: {order}")
            user = request.user
            customer_profile = CustomerProfile.objects.get(user=user)
            amount = order.total_amount
            print(f'TOTAL COST: {amount}')
            reference = timezone.now().strftime('%Y%m%d%H%M%S')

            transaction = Transaction.objects.create(
                entity=customer_profile,
                order=order,
                amount=amount,
                transaction_type='order_payment',
                payment_gateway_ref=reference
            )
            transaction.save()
            try:
                response = requests.post(
                    url='https://api.paystack.co/transaction/initialize',
                    headers={
                        'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
                        'Content-Type': 'application/json'
                    },
                    json={
                        'amount': int(amount * 100),  # Convert to kobo
                        # 'email': user.email,
                        'email': 'test@example.com',  # Use a test email for now
                        'reference': reference,
                        'callback_url': f'http://{request.get_host()}/api/transactions/{reference}/success/',
                        'metadata': {
                            'cancel_action': f'http://{request.get_host()}/api/transactions/{reference}/cancel/',
                        }
                    }
                )
                response_data = response.json()
                print('Response from Paystack:', response_data)
                if not response_data.get('status'):
                    print('Error initializing transaction:', response_data)
                    return Response({'error': 'An error occurred while initializing the transaction'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                # Get the authorization URL and access code
                auth_url = response_data['data']['authorization_url']
                access_code = response_data['data']['access_code']
                # Send the auth URL and reference back to the user
                return Response({'auth_url': auth_url, 'reference': reference}, status=status.HTTP_201_CREATED)
            except Exception as e:
                return Response({'error': f'An error occurred while communicating with the payment gateway: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print('Error initializing transaction:', e)
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
class TransactionCancelView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    def cancel_transaction(self, request, pk=None):
        reference = request.data.get('reference')
        if not reference:
            return Response({'error': 'Reference is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            transaction = Transaction.objects.get(payment_gateway_ref=reference)
            transaction.status = 'cancelled'
            transaction.save()
            return Response({'message': 'Transaction cancelled successfully'}, status=status.HTTP_200_OK)
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
# called after payment is successful, frontend will redirect to this url to verify the transaction
class TransactionVerifyView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TransactionSerializer
    def verify_transaction(self, request):
        reference = request.data.get('reference')
        if not reference:
            return Response({'error': 'Reference is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            response = requests.get(
                url=f'https://api.paystack.co/transaction/verify/{reference}',
                headers={
                    'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
                    'Content-Type': 'application/json'
                }
            )
            response_data = response.json()
            print('Response from Paystack verification:', response_data)
            if not response_data.get('status'):
                return Response({'error': 'An error occurred while verifying the transaction'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            if response_data['data']['status'] == 'success':
                transaction = Transaction.objects.get(payment_gateway_ref=reference)
                transaction.status = 'success'
                transaction.completed_at = timezone.now()
                transaction.save()
                # Update the order to paid
                order = transaction.order
                order.status = 'paid'
                # order.paid = True
                order.save(update_fields=['status'])
                return Response({'message': 'Transaction successful'}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Transaction failed'}, status=status.HTTP_400_BAD_REQUEST)
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print('Error verifying transaction:', e)
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)