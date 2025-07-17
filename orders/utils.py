
def generate_delivery_confirm_code():
    """
    Generates a random 4-digit delivery confirmation code.
    """
    import random
    return str(random.randint(1000, 9999))