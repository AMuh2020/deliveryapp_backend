from firebase_admin import messaging
# test fcm token of android emulator
# registration_token = 'fH6MpRG8QimTIiwxmlUmF3:APA91bG0OMb9W4-tqPHKlT4torOJsDmFB57RaPDYfnrB52FLWKCyoZ7p_C72h6XdULn6ZDZX-TBwE3f_QcOABFZACQhVdS6M4ato3vRFHFrHCMcsHGBbeYNzkSwBJy0Y85sssygWgBqn'
registration_token = 'cqlIHI9rRKKoDJ79ulrpL9:APA91bHm0GP5tY7OTOxlEl8gbrdX9OyxWoiIUH_m6NtagPXYNvHP4FueuqHgUoyyvni1Ih57GjTfc1UF-MLab6MSA1mrnHe_GJUdiOPXt35qHC74Pf1zNGI'

# send push message
def send_push_message(data, to):
    print(f"Sending push message to {to} with data: {data}")
    message = messaging.Message(
        data=data,
        token=to, # this device for now
    )
    response = messaging.send(message)
    print('Successfully sent message:', response)
    return

# send_push_message({}, registration_token)

# so far
# used for order confirmation
# used for order status updates