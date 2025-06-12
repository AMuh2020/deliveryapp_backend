# from django.shortcuts import render
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from .models import Transaction
# from orders.models import Order
# import requests
# from django.conf import settings
# from rest_framework.permissions import IsAuthenticated
# from django.utils import timezone

# # Create your views here.
# class InitTransactionView(APIView):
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