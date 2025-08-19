from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics, viewsets
from rest_framework.decorators import action
from .models import Transaction
from orders.models import Order
import requests
from django.conf import settings
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from .serializers import TransactionSerializer
from users.models import CustomerProfile
from django.contrib.contenttypes.models import ContentType
import uuid6
    
class TransactionViewSet(viewsets.GenericViewSet):
    """
    ViewSet for handling transaction operations with custom actions
    """
    permission_classes = [IsAuthenticated]
    serializer_class = TransactionSerializer
    queryset = Transaction.objects.all()
    lookup_field = 'psp_reference'
    lookup_value_regex = '[^/]+'  # Allow any characters except forward slash

    @action(detail=False, methods=['post'], url_path='init')
    def init_transaction(self, request):
        """Initialize a new transaction"""
        order_id = request.data.get('order_id')
        print(f"Order ID: {order_id}")
        if not order_id:
            return Response({'error': 'Order ID is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            order = Order.objects.get(id=order_id)
            print(f"Order found: {order}")
            user = request.user
            amount = order.total_amount
            customer_profile = CustomerProfile.objects.get(user=user)
            print(f'TOTAL COST: {amount}')

            transaction = Transaction.objects.create(
                order=order,
                transaction_type=Transaction.TransactionType.CUSTOMER_PAYMENT,
                amount=amount,
                currency='NGN',
                status=Transaction.TransactionStatus.PENDING,
                transaction_date=timezone.now(),
                psp_reference=uuid6.uuid7(),
                source_content_type=ContentType.objects.get_for_model(CustomerProfile),
                source_object_id=customer_profile.user.id,
                destination_content_type=None,
                destination_object_id=None,
                notes=f"Transaction initiated at {timezone.now()} for customer {str(customer_profile)} paying for order {str(order)}"
            )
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
                        'reference': str(transaction.psp_reference),  # Convert UUID to string for API
                        'callback_url': f'https://{request.get_host()}/api/transactions/{transaction.psp_reference}/success/',
                        'metadata': {
                            'cancel_action': f'https://{request.get_host()}/api/transactions/{transaction.psp_reference}/cancel/',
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
                # access_code = response_data['data']['access_code']
                # Send the auth URL and reference back to the user
                return Response({'auth_url': auth_url, 'reference': transaction.psp_reference}, status=status.HTTP_201_CREATED)
            except Exception as e:
                return Response({'error': f'An error occurred while communicating with the payment gateway: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print('Error initializing transaction:', e)
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['post'], url_path='verify')
    def verify_transaction(self, request, psp_reference=None):
        """Verify the transaction with Paystack and update the order status"""
        print(f"Verifying transaction with reference: {psp_reference}")
        try:
            transaction = Transaction.objects.get(psp_reference=psp_reference)
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        
        # If already processed (probably by webhook), just return success
        if transaction.status == Transaction.TransactionStatus.COMPLETED:
            return Response({"message":"Transaction already processed."}, status=status.HTTP_200_OK)
        
        try:
            response = requests.get(
                url=f'https://api.paystack.co/transaction/verify/{psp_reference}',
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
                return self._process_successful_payment(psp_reference, response_data['data']['id'])
            else:
                return Response({'error': 'Transaction failed'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            print('Error verifying transaction:', e)
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel_transaction(self, request, psp_reference=None):
        """Cancel a transaction"""
        try:
            transaction = Transaction.objects.get(psp_reference=psp_reference)
            transaction.status = Transaction.TransactionStatus.CANCELLED
            transaction.save()
            return Response({'message': 'Transaction cancelled successfully'}, status=status.HTTP_200_OK)
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _process_successful_payment(self, reference, paystack_id):
        """Common logic for processing successful payments"""
        try:
            transaction = Transaction.objects.select_related('order').get(psp_reference=reference)

            # Prevent duplicate processing
            if transaction.status == Transaction.TransactionStatus.COMPLETED:
                return Response({'message': 'Transaction already processed'}, status=status.HTTP_200_OK)
            
            # Update transaction
            transaction.psp_transaction_id = paystack_id
            transaction.status = Transaction.TransactionStatus.COMPLETED
            transaction.save()
            print(f"Transaction {transaction.id} marked as completed.")
            
            # Update order with fresh data from database
            order = Order.objects.get(id=transaction.order.id)
            order.status = Order.Status.PAID
            order.payment_status = Order.PaymentStatus.PAID
            order.save(update_fields=['status', 'payment_status'])
            print(f"Order {order.id} status updated to 'PAID'.")
            
            return Response({'message': 'Transaction successful'}, status=status.HTTP_200_OK)
            
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print(f'Error processing successful payment: {e}')
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# refund transaction
class TransactionRefundView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk=None):
        return Response({'error': 'Refund functionality is not implemented yet'}, status=status.HTTP_501_NOT_IMPLEMENTED)

        # TODO: ENABLE REFUNDS

        reference = request.data.get('reference')
        if not reference:
            return Response({'error': 'Reference is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            transaction = Transaction.objects.get(psp_reference=reference)
            if transaction.status != Transaction.TransactionStatus.COMPLETED:
                return Response({'error': 'Only completed transactions can be refunded'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Call Paystack refund API
            response = requests.post(
                url=f'https://api.paystack.co/refund',
                headers={
                    'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
                    'Content-Type': 'application/json'
                },
                json={
                    'transaction': reference,
                    'amount': int(transaction.amount * 100)  # Convert to kobo
                }
            )
            response_data = response.json()
            print('Response from Paystack refund:', response_data)
            
            if not response_data.get('status'):
                return Response({'error': 'An error occurred while processing the refund'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # Update transaction status
            transaction.status = Transaction.TransactionStatus.REFUNDED
            transaction.save()
            
            return Response({'message': 'Transaction refunded successfully'}, status=status.HTTP_200_OK)
        
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print(f'Error processing refund: {e}')
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# webhook to handle transaction updates from Paystack
class TransactionWebhookView(APIView):
    permission_classes = []  # No auth needed for webhooks
    
    def post(self, request, *args, **kwargs):
        data = request.data
        print('Webhook data received:', data)
        
        # TODO: Verify webhook signature in production
        # if not self._verify_webhook_signature(request):
        #     print('Invalid webhook signature')
        #     return Response({'error': 'Invalid signature'}, status=400)
        # TODO: Monitor webhook events
        event = data.get('event')
        if event == 'charge.success':
            reference = data['data']['reference']
            return self._handle_successful_payment(reference, data)
        elif event == 'charge.failed':
            reference = data['data']['reference']
            return self._handle_failed_payment(reference, data)
        else:
            return Response({'error': 'Unsupported event type'}, status=status.HTTP_400_BAD_REQUEST)
    
    def _verify_webhook_signature(self, request):
        """Verify the webhook signature from Paystack"""
        signature = request.headers.get('x-paystack-signature')
        if not signature:
            return False
        
        # Use your secret key to verify the signature
        expected_signature = self._generate_signature(request.body)
        return signature == expected_signature
    
    def _generate_signature(self, payload):
        """Generate the expected signature for the webhook payload"""
        import hmac
        import hashlib
        secret = settings.PAYSTACK_SECRET_KEY.encode('utf-8')
        return hmac.new(secret, payload, hashlib.sha256).hexdigest()

    def _handle_successful_payment(self, reference, webhook_data):
        """Handle successful payment from webhook"""
        try:
            return self._process_successful_payment(reference)
        except Exception as e:
            print(f"Webhook error processing payment: {e}")
            return Response({'error': 'Processing failed'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _handle_failed_payment(self, reference, webhook_data):
        """Handle failed payment from webhook"""
        try:
            transaction = Transaction.objects.get(psp_reference=reference)
            if transaction.status != Transaction.TransactionStatus.CANCELLED:
                transaction.status = Transaction.TransactionStatus.FAILED
                transaction.save()
            return Response({'message': 'Payment failure processed'}, status=status.HTTP_200_OK)
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print(f"Webhook error processing failure: {e}")
            return Response({'error': 'Processing failed'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)