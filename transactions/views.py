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

# # Create your views here.
# class InitOrderTransactionView(APIView):
#     permission_classes = [IsAuthenticated]
#     def post(self, request):
#         order_obj = Order.objects.get(id=request.data['order_id'])
#         user = request.user
#         print(user.email)
#         amount = order_obj.total
#         # print(f'TOTAL COST: {amount}')
#         converted_amount = amount * 100 #paystack api requires niara in kobo
#         # print(f'CONVERTED AMOUNT: {converted_amount}')

#         # transaction reference - order_id-user_id maybe datetime as well
#         # reference = f'{order_obj.id}-{user.id}'
#         reference = timezone.now().strftime('%Y%m%d%H%M%S')

#         # print(f'http://{request.get_host()}/api/transaction/success/{reference}')
#         # initially create a transaction
#         transaction = Transaction.objects.create(
#             user=user,
#             amount=amount,
#             reference=reference,
#             order=Order.objects.get(id=request.data['order_id'])
#         )
#         transaction.save()
#         try:
#             response = requests.post(
#                 url='https://api.paystack.co/transaction/initialize',
#                 headers={
#                     'Authorization': f'Bearer sk_test_f2a6edada2374d0fb843aefb1d3fffe371744ce7',
#                     # 'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
#                     'Content-Type': 'application/json'
#                 },
#                 json={
#                     'amount': str(converted_amount), # convert to kobo
#                     'email': user.email,
#                     'reference': reference,
#                     'callback_url': f'http://{request.get_host()}/api/transaction/success/{reference}',
#                     'metadata': {
#                         'cancel_action': f'http://{request.get_host()}/api/transaction/cancel/{reference}',
#                     }
#                 }
#             )
#             response_data = response.json()
#             print(response_data)
#             if response_data['status'] != True:
#                 return Response({'error':'An error occured'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
#             # get the authorization url and access code
#             auth_url = response_data['data']['authorization_url']
#             access_code = response_data['data']['access_code']
#             # reference_from_paystack = response_data['data']['reference']
#             # sends auth_url and reference back to the user
#             return Response({'auth_url':auth_url,'reference':reference}, status=status.HTTP_201_CREATED)
#         except Exception as e:
#             print(e)
#             return Response({'error': 'An error occurred'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# class CancelTransactionView(APIView):
#     permission_classes = [IsAuthenticated]
#     def post(self, request, *args, **kwargs):
#         reference = request.data['reference']
#         try:
#             # get the transaction
#             transaction = Transaction.objects.get(reference=reference)
#             # update the transaction to cancelled
#             transaction.state = 'cancelled'
#             transaction.save()
#             return Response({'message':'Transaction cancelled'}, status=status.HTTP_201_CREATED)
#         except Exception as e:
#             print(e)
#             return Response({'error': 'An error occurred'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# # after payment is successful, frontend will redirect to this url to verify the transaction
# class VerifyTransactionView(APIView):
#     permission_classes = [IsAuthenticated]
#     def post(self, request):
#         reference = request.data['reference']
#         try:
#             # verify the transaction
#             response = requests.get(
#                 url=f'https://api.paystack.co/transaction/verify/{reference}',
#                 headers={
#                     # 'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
#                     'Authorization': f'Bearer sk_test_f2a6edada2374d0fb843aefb1d3fffe371744ce7',
#                     'Content-Type': 'application/json'
#                 }
#             )
#             # response example response at https://paystack.com/docs/api/transaction/#verify
#             response_data = response.json()
#             print(response_data)
#             if response_data['status'] != True:
#                 return Response({'error':'An error occured'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
#             print('RESPONSE DATA: ', response_data['data']['status'])
#             # check if the transaction was successful
#             if response_data['data']['status'] == 'success':
#                 # update the transaction to success
#                 transaction = Transaction.objects.get(reference=reference)
#                 transaction.state = 'success'
#                 transaction.completed_at = timezone.now()
#                 transaction.save()

#                 # update the order to paid
#                 order = Order.objects.get(id=transaction.order.id)
#                 order.paid = True
#                 order.save()
#                 # the response from paystack also has other data that can be saved - todo
#                 return Response({'message':'Transaction successful'}, status=status.HTTP_200_OK)
#             else:
#                 return Response({'error':'Transaction failed'}, status=status.HTTP_400_BAD_REQUEST)
#         except Exception as e:
#             print(e)
#             return Response({'error': 'An error occurred'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# class PaymentProcessorWebhook(APIView):
#     def post(self, request):
#         print(request.data)
#         return Response({'message':'Webhook received'}, status=status.HTTP_200_OK)
    
#     def get(self, request):
#         print(request.data)
#         return Response({'message':'Webhook received'}, status=status.HTTP_200_OK)

# def payment_success(request, reference):
#     return render(request, 'transactions/success.html', {'reference':reference})

# class TransactionView(generics.GenericAPIView):
#     queryset = Transaction.objects.all()
#     serializer_class = TransactionSerializer
#     permission_classes = [IsAuthenticated]
    
#     def get(self, request, *args, **kwargs):
#         user = request.user
#         transactions = Transaction.objects.filter(entity_type='customer', entity_id=user.id).order_by('-timestamp')
#         serializer = TransactionSerializer(transactions, many=True)
#         return Response(serializer.data, status=status.HTTP_200_OK)

#     def post(self, request, *args, **kwargs):
#         serializer = TransactionSerializer(data=request.data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data, status=status.HTTP_201_CREATED)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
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
                        'callback_url': f'http://{request.get_host()}/api/transaction/success/{reference}',
                        'metadata': {
                            'cancel_action': f'http://{request.get_host()}/api/transaction/cancel/{reference}',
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
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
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
            if not response_data.get('status'):
                return Response({'error': 'An error occurred while verifying the transaction'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            if response_data['data']['status'] == 'success':
                transaction = Transaction.objects.get(payment_gateway_ref=reference)
                transaction.status = 'success'
                transaction.completed_at = timezone.now()
                transaction.save()
                # Update the order to paid
                order = transaction.order
                order.paid = True
                order.save()
                return Response({'message': 'Transaction successful'}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Transaction failed'}, status=status.HTTP_400_BAD_REQUEST)
        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print('Error verifying transaction:', e)
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)