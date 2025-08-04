
def generate_otp_code():
    """
    Generate a 4-digit OTP code.
    """
    import random
    return str(random.randint(1000, 9999))