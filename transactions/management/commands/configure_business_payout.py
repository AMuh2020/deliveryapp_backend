import requests
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from businesses.models import Business
from django.db import transaction

class Command(BaseCommand):
    help = 'Configure Paystack transfer recipient for a business'

    def add_arguments(self, parser):
        parser.add_argument('business_id', type=int, help='ID of the business')
        parser.add_argument('account_number', type=str, help='Bank account number')
        parser.add_argument('bank_code', type=str, help='Bank code')
        parser.add_argument(
            '--force', 
            action='store_true', 
            help='Force update if recipient code already exists'
        )

    def handle(self, *args, **options):
        business_id = options['business_id']
        account_number = options['account_number']
        bank_code = options['bank_code']
        force = options['force']

        try:
            # Fetch the business
            business = Business.objects.get(pk=business_id)
        except Business.DoesNotExist:
            raise CommandError(f'Business with ID {business_id} does not exist')

        # Check if the business already has a recipient code
        if business.paystack_recipient_code and not force:
            self.stdout.write(self.style.WARNING(
                f'Business {business.name} already has a Paystack recipient code: {business.paystack_recipient_code}'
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
                        'name': business.name,
                        'account_number': account_number,
                        'bank_code': bank_code,
                        'currency': 'NGN',
                        'description': f'Business payout account for {business.name}'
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

                # Update the business with the new recipient code and bank details
                business.paystack_recipient_code = recipient_code
                business.account_number = account_number
                business.bank_code = bank_code
                business.bank_name = bank_name
                business.save()

                self.stdout.write(self.style.SUCCESS(
                    f'Successfully configured payout for {business.name} with bank {bank_name}'
                ))
                self.stdout.write(f'Recipient code: {recipient_code}')

        except requests.RequestException as e:
            raise CommandError(f'Failed to create transfer recipient: {str(e)}')
        except Exception as e:
            raise CommandError(f'An error occurred: {str(e)}')
