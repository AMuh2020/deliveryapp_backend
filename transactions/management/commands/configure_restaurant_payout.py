"""
Command to set up or update payout configuration for a restaurant.

APIs used:
    List banks:
        curl https://api.paystack.co/bank/resolve?account_number=0001234567&bank_code=058
        -H "Authorization: Bearer YOUR_SECRET_KEY"
        -X GET
    response:
        ...

    Create recipient:
        curl https://api.paystack.co/transferrecipient
        -H "Authorization: Bearer YOUR_SECRET_KEY"
        -H "Content-Type: application/json"
        -d '{ "type": "nuban", 
            "name": "John Doe", 
            "account_number": "0001234567", 
            "bank_code": "058", 
            "currency": "NGN"
            }'
        -X POST
    response:
        {
            "status": true,
            "message": "Transfer recipient created successfully",
            "data": {
                "active": true,
                "createdAt": "2022-02-21T11:35:59.302Z",
                "currency": "NGN",
                "domain": "test",
                "email": "revs@ore.com",
                "id": 25747878,
                "integration": 463433,
                "name": "Revs Ore",
                "recipient_code": "RCP_wql6bj95bll7m6h",
                "type": "authorization",
                "updatedAt": "2022-02-21T11:35:59.302Z",
                "is_deleted": false,
                "isDeleted": false,
                "details": {
                    "authorization_code": "AUTH_ncx8hews93",
                    "account_number": null,
                    "account_name": null,
                    "bank_code": "057",
                    "bank_name": "Zenith Bank"
                }
            }
        } 
"""
import requests
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from restaurants.models import Restaurant
from django.db import transaction

class Command(BaseCommand):
    help = 'Configure Paystack transfer recipient for a restaurant'

    def add_arguments(self, parser):
        parser.add_argument('restaurant_id', type=int, help='ID of the restaurant')
        parser.add_argument('account_number', type=str, help='Bank account number')
        parser.add_argument('bank_code', type=str, help='Bank code')
        parser.add_argument(
            '--force', 
            action='store_true', 
            help='Force update if recipient code already exists'
        )

    def handle(self, *args, **options):
        restaurant_id = options['restaurant_id']
        account_number = options['account_number']
        bank_code = options['bank_code']
        force = options['force']

        try:
            # Fetch the restaurant
            restaurant = Restaurant.objects.get(pk=restaurant_id)
        except Restaurant.DoesNotExist:
            raise CommandError(f'Restaurant with ID {restaurant_id} does not exist')

        # Check if the restaurant already has a recipient code
        if restaurant.paystack_recipient_code and not force:
            self.stdout.write(self.style.WARNING(
                f'Restaurant {restaurant.name} already has a Paystack recipient code: {restaurant.paystack_recipient_code}'
            ))
            user_input = input("Do you want to update the recipient code? (y/n): ")
            if user_input.lower() != 'y':
                self.stdout.write(self.style.SUCCESS('Operation canceled'))
                return

        # Get Paystack API key from settings
        secret_key = getattr(settings, 'PAYSTACK_SECRET_KEY', None)
        if not secret_key:
            raise CommandError('PAYSTACK_SECRET_KEY is not configured in settings')

        # Create or update the transfer recipient
        try:
            with transaction.atomic():
                # Make API request to Paystack to create transfer recipient
                response = requests.post(
                    url='https://api.paystack.co/transferrecipient',
                    headers={
                        'Authorization': f'Bearer {secret_key}',
                        'Content-Type': 'application/json'
                    },
                    json={
                        'type': 'nuban',
                        'name': restaurant.name,
                        'account_number': account_number,
                        'bank_code': bank_code,
                        'currency': 'NGN',
                        'description': f'Restaurant payout account for {restaurant.name}'
                    }
                )
                response.raise_for_status()
                result = response.json()

                if not result.get('status'):
                    raise CommandError(f"Paystack API error: {result.get('message')}")

                recipient_data = result.get('data', {})
                recipient_code = recipient_data.get('recipient_code')
                bank_name = recipient_data.get('details', {}).get('bank_name')

                if not recipient_code:
                    raise CommandError("Failed to get recipient_code from Paystack response")

                # Update the restaurant with the new recipient code and bank details
                restaurant.paystack_recipient_code = recipient_code
                restaurant.account_number = account_number
                restaurant.bank_code = bank_code
                restaurant.bank_name = bank_name
                restaurant.save()

                self.stdout.write(self.style.SUCCESS(
                    f'Successfully configured payout for {restaurant.name} with bank {bank_name}'
                ))
                self.stdout.write(f'Recipient code: {recipient_code}')

        except requests.RequestException as e:
            raise CommandError(f'Failed to create transfer recipient: {str(e)}')
        except Exception as e:
            raise CommandError(f'An error occurred: {str(e)}')