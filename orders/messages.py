from firebase_admin import messaging
# test fcm token of android emulator
# registration_token = 'fH6MpRG8QimTIiwxmlUmF3:APA91bG0OMb9W4-tqPHKlT4torOJsDmFB57RaPDYfnrB52FLWKCyoZ7p_C72h6XdULn6ZDZX-TBwE3f_QcOABFZACQhVdS6M4ato3vRFHFrHCMcsHGBbeYNzkSwBJy0Y85sssygWgBqn'
registration_token = 'cqlIHI9rRKKoDJ79ulrpL9:APA91bHm0GP5tY7OTOxlEl8gbrdX9OyxWoiIUH_m6NtagPXYNvHP4FueuqHgUoyyvni1Ih57GjTfc1UF-MLab6MSA1mrnHe_GJUdiOPXt35qHC74Pf1zNGI'

# send push message
def send_push_message(data, to, notification_message, bulk=False):
    """Send a push message using Firebase Cloud Messaging (FCM).
    Args:
        data (dict): The data to send in the push message.
        to (str): The FCM registration token or topic to send the message to.
        notification_message (dict): The notification message payload.
        bulk (bool): If True, sends the message to multiple tokens.
    """
    print(f"Sending push message to {to} with data: {data}")
    notification = messaging.Notification(
        title=notification_message.get('title', ''),
        body=notification_message.get('body', ''),
        image='https://amalgbewa.com/images/GbeWa.png'
    )
    if bulk:
        try:
            # For bulk messages, use the `send_multicast` method
            message = messaging.MulticastMessage(
                data=data,
                notification=notification,
                tokens=to,  # `to` should be a list of tokens for bulk messages
            )
            response = messaging.send_multicast(message)
            print('Successfully sent bulk message:', response)
            if response.failure_count > 0:
                responses = response.responses
                failed_tokens = []
                for idx, resp in enumerate(responses):
                    if not resp.success:
                        # The order of responses corresponds to the order of the registration tokens.
                        failed_tokens.append(to[idx])
                print(f'List of tokens that caused failures: {failed_tokens}')
            return True
        except Exception as e:
            print(f"ERROR: Failed to send bulk FCM message: {e}")
            return False
    else:
        try:
            message = messaging.Message(
                data=data,
                notification=notification,
                token=to,
            )
            response = messaging.send(message)
            print('Successfully sent message:', response)
            return True
        except Exception as e:
            print('Error sending message:', e)
            return False
        

# send_push_message({}, registration_token)

# so far
# used for order confirmation
# used for order status updates