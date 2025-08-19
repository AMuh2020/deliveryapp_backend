from .models import Transaction
import uuid6
from django.contrib.contenttypes.models import ContentType
import requests
from django.conf import settings
from django.utils import timezone
# paying restaurant
def pay_restaurant(order, restaurant, amount):
    """
    Function to handle the logic of paying the restaurant for an order.
    This function will be synchronous as it interacts directly with the ORM.
    """
    if not restaurant.paystack_recipient_code:
        print(f"Restaurant {restaurant.name} does not have a Paystack recipient code.")
        return False
    
    # TODO: logic here to take out paystack fees https://paystack.com/pricing
    if amount <= 5000:
        amount -= 10
    elif 5000 < amount <= 50000:
        amount -= 25
    elif amount > 50000:
        amount -= 50

    # take out the commission
    # commission_percentage = 0.05  # Assuming a 5% commission
    # print(f"DEBUG: Commission for restaurant {restaurant.name}: {amount * commission_percentage}")
    # amount -= amount * commission_percentage
    # print(f"DEBUG: Amount after commission for restaurant {restaurant.name}: {amount}")
    # Logic to pay the restaurant
    restaurant_payout_transaction = Transaction.objects.create(
        order=order,
        transaction_type=Transaction.TransactionType.RESTAURANT_PAYOUT,
        amount=-amount,
        currency='NGN',
        status=Transaction.TransactionStatus.PENDING,
        transaction_date=timezone.now(),
        psp_reference=uuid6.uuid7,
        destination_content_type=ContentType.objects.get_for_model(restaurant),
        destination_object_id=restaurant.id,
        notes=f"Restaurant payout initiated at {timezone.now()} for restaurant {str(restaurant)} for order {str(order)}"
    )

    # transfer request to paystack
    try:
        response = requests.post(
            url='https://api.paystack.co/transfer',
            headers={
                'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
                'Content-Type': 'application/json'
            },
            json={
                'source': 'balance',
                'amount': int(amount * 100),  # Convert to kobo
                'reference': restaurant_payout_transaction.psp_reference,
                'currency': 'NGN',
                'recipient': restaurant.paystack_recipient_code,  # Assuming restaurant has a paystack recipient code
            }
        )
        response.raise_for_status()  # Raise an error for HTTP errors
    except requests.RequestException as e:
        restaurant_payout_transaction.status = Transaction.TransactionStatus.FAILED
        restaurant_payout_transaction.error_message = str(e)
        restaurant_payout_transaction.save()
        return False

    # If successful, update the transaction status
    restaurant_payout_transaction.status = Transaction.TransactionStatus.COMPLETED
    restaurant_payout_transaction.save()
    return True

def pay_driver(order, driver, amount):
    """
    Service function to handle the logic of paying a driver for an order.
    This function will be synchronous as it interacts directly with the ORM.
    """

    if not driver.paystack_recipient_code:
        print(f"Driver {driver.user.username} does not have a Paystack recipient code.")
        return False

    # TODO: should we take out paystack fees here too?
    # drivers arent paid a lot...
    if amount <= 5000:
        amount -= 10
    elif 5000 < amount <= 50000:
        amount -= 25
    elif amount > 50000:
        amount -= 50

    # Logic to pay the driver
    driver_payout_transaction = Transaction.objects.create(
        order=order,
        transaction_type=Transaction.TransactionType.DRIVER_PAYOUT,
        amount=-amount,
        currency='NGN',
        status=Transaction.TransactionStatus.PENDING,
        transaction_date=timezone.now(),
        psp_reference=uuid6.uuid7,
        destination_content_type=ContentType.objects.get_for_model(driver),
        destination_object_id=driver.id,
        notes=f"Driver payout initiated at {timezone.now()} for driver {str(driver)} for order {str(order)}"
    )

    # transfer request to paystack
    try:
        response = requests.post(
            url='https://api.paystack.co/transfer',
            headers={
                'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
                'Content-Type': 'application/json'
            },
            json={
                'source': 'balance',
                'amount': int(amount * 100),  # Convert to kobo
                'reference': driver_payout_transaction.psp_reference,
                'currency': 'NGN',
                'recipient': driver.paystack_recipient_code,  # Assuming driver has a paystack recipient code
            }
        )
        response.raise_for_status()  # Raise an error for HTTP errors
    except requests.RequestException as e:
        driver_payout_transaction.status = Transaction.TransactionStatus.FAILED
        driver_payout_transaction.error_message = str(e)
        driver_payout_transaction.save()
        return False

    # If successful, update the transaction status
    driver_payout_transaction.status = Transaction.TransactionStatus.COMPLETED
    driver_payout_transaction.save()
    return True