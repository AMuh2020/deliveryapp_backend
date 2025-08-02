# SMS SERVICE, API WILL GO HERE 
from django.conf import settings
import requests
# send_otp_code function will be used to send OTP code to the user

def send_otp_code(otp_code, phone_number):
    """
    Function to send OTP code to the user's phone number.
    This is a placeholder function. You can integrate with any SMS service provider.
    """
    print(f"DEBUG: Sending OTP code {otp_code} to phone number {phone_number}")
    # TODO: figure out number format in the database
    # remove plus or it was never stored with plus
    # example
    # curl --location 'https://my.kudisms.net/api/otp' \
    # --form 'token="api key"' \
    # --form 'senderID="ABC Ltd"' \
    # --form 'recipients="234xxxxxxxxxx"' \
    # --form 'otp="1234"' \
    # --form 'appnamecode="6264483761"' \
    # --form 'templatecode="4674358581"'
    response = requests.post(
        url='https://my.kudisms.net/api/otp',
        data={
            'token': settings.KUDISMS_API_KEY,
            'senderID': 'GbeWa',
            # 'recipients': phone_number,
            'recipients': '2347073703724',  # For testing, replace with actual phone number
            'otp': otp_code,
            'appnamecode': '5375222873',
            'templatecode': '44322284'
        }
    )
    print(f"DEBUG: Response from SMS service: {response.status_code}, {response.text}")
    if response.status_code == 200:
        response_data = response.json()
        print(f"message: {response_data.get('msg')}")
        if response_data.get('status') == 'error':
            return False
        print("DEBUG: Message sent successfully.")
        return True
    else:
        print(f"DEBUG: Failed to send OTP code. Status code: {response.status_code}, Response: {response.text}")
        return False
    # Here you would integrate with an SMS service API to send the OTP
    # For example, using Twilio, Nexmo, etc.
    # raise NotImplementedError("SMS sending functionality not implemented yet.")

# def code_to_message(code):
#     """
#     000=Message Sent Successfully
#     009=You are only allowed to send maximum of 6 pages of SMS at once
#     401=The request could not be completed
#     100=Token provided is invalid
#     101=The account has been deactivated, please contact the admin.
#     103=The gateway selected doesn't exist
#     104=Blocked message keyword(s)
#     105=The sender ID used has been blocked
#     106=The sender ID used do not exist
#     107=Please provide a valid phone number
#     108=The total amount of recipients is more than the required batch size of 100
#     109=You do not have enough credit balance to perform the transaction
#     111=Only approved promotional Sender ID allowed
#     114=No package attached to this service
#     185=No route attached to this package
#     187=The request could not be processed
#     188=The sender ID is unapproved
#     300=There are missing parameters
#     """
#     match response_data['error_code']:
#         case '000':
#             print("DEBUG: Message sent successfully.")
#             return 
#         case '009':
#             print("DEBUG: Maximum of 6 pages of SMS allowed at once.")
#         case '401':
#             print("DEBUG: The request could not be completed.")
#         case '100':
#             print("DEBUG: Invalid token provided.")
#         case '101':
#             print("DEBUG: Account has been deactivated, please contact the admin.")
#         case '103':
#             print("DEBUG: The gateway selected doesn't exist.")
#         case '104':
#             print("DEBUG: Blocked message keyword(s).")
#         case '105':
#             print("DEBUG: The sender ID used has been blocked.")
#         case '106':
#             print("DEBUG: The sender ID used does not exist.")
#         case '107':
#             print("DEBUG: Please provide a valid phone number.")
#         case '108':
#             print("DEBUG: Total amount of recipients exceeds batch size of 100.")
#         case '109':
#             print("DEBUG: Not enough credit balance to perform the transaction.")
#         case '111':
#             print("DEBUG: Only approved promotional Sender ID allowed.")
#         case '114':
#             print("DEBUG: No package attached to this service.")
#         case '185':
#             print("DEBUG: No route attached to this package.")
#         case '187':
#             print("DEBUG: The request could not be processed.")
#         case '188':
#             print("DEBUG: The sender ID is unapproved.")
#         case '300':
#             print("DEBUG: Missing parameters in the request.")