from django.db import models
# from orders.models import Order
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
import uuid6

# class PayoutBatch(models.Model):
#     class BatchType(models.TextChoices):
#         DRIVER_PAYOUT = 'driver_payout', 'Driver Payout'
#         RESTAURANT_PAYOUT = 'restaurant_payout', 'Restaurant Payout'

#     class BatchStatus(models.TextChoices):
#         PENDING = 'pending', 'Pending'
#         COMPLETED = 'completed', 'Completed'
#         FAILED = 'failed', 'Failed'

#     id = models.UUIDField(primary_key=True, default=uuid6.uuid7, editable=False)
#     batch_type = models.CharField(
#         max_length=20,
#         choices=BatchType.choices,
#         help_text="Type of entities being paid out in this batch (Driver or Restaurant)."
#     )
#     total_amount = models.DecimalField(max_digits=10, decimal_places=2,
#                                        help_text="Total amount disbursed in this batch.")
#     currency = models.CharField(max_length=3, default='NGN',
#                                 help_text="Currency of the payout (e.g., 'NGN', 'USD').")
#     status = models.CharField(
#         max_length=10,
#         choices=BatchStatus.choices,
#         default=BatchStatus.PENDING,
#         help_text="Status of the payout batch."
#     )
#     start_date = models.DateField(help_text="Start date of the period covered by this batch.")
#     end_date = models.DateField(help_text="End date of the period covered by this batch.")
#     processed_at = models.DateTimeField(auto_now_add=True,
#                                         help_text="Timestamp when the batch was processed.")
#     payment_processor_batch_id = models.CharField(max_length=255, null=True, blank=True,
#                                                   help_text="Batch ID from the payment gateway (if applicable).")
#     notes = models.TextField(null=True, blank=True)

#     class Meta:
#         verbose_name = "Payout Batch"
#         verbose_name_plural = "Payout Batches"
#         ordering = ['-processed_at']

#     def __str__(self):
#         return f"Payout Batch {self.id} ({self.batch_type}) - {self.status}"

class Transaction(models.Model):
    class TransactionType(models.TextChoices):
        CUSTOMER_PAYMENT = 'customer_payment', 'Customer Payment'
        DRIVER_PAYOUT = 'driver_payout', 'Driver Payout'
        RESTAURANT_PAYOUT = 'restaurant_payout', 'Restaurant Payout'
        REFUND = 'refund', 'Refund'
        PLATFORM_FEE = 'platform_fee', 'Platform Fee'
        PAYMENT_PROCESSOR_FEE = 'payment_processor_fee', 'Payment Processor Fee'
        PLATFORM_REVENUE_TRANSFER = 'platform_revenue_transfer', 'Platform Revenue Transfer'

    class TransactionStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'
        REFUNDED = 'refunded', 'Refunded'
        CANCELLED = 'cancelled', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid6.uuid7, editable=False)
    order = models.ForeignKey('orders.Order', on_delete=models.SET_NULL, null=True, blank=True,
                              related_name='transactions',
                              help_text="Related order, if applicable.")
    # payout_batch = models.ForeignKey(PayoutBatch, on_delete=models.SET_NULL, null=True, blank=True,
    #                                  related_name='transactions_in_batch',
    #                                  help_text="Related payout batch, if this is part of one.")

    transaction_type = models.CharField(
        max_length=30,
        choices=TransactionType.choices,
        help_text="Type of the financial transaction."
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Monetary value of the transaction. Positive for inflow, negative for outflow."
    )
    currency = models.CharField(max_length=3, default='NGN',
                                help_text="Currency of the transaction (e.g., 'NGN', 'USD').")
    status = models.CharField(
        max_length=15,
        choices=TransactionStatus.choices,
        default=TransactionStatus.PENDING,
        help_text="Current status of the transaction."
    )
    transaction_date = models.DateTimeField(
        auto_now_add=True,
        help_text="Date and time when the transaction occurred or was initiated."
    )
    psp_reference = models.CharField(
        max_length=255, unique=True,
        help_text="Unique reference ID set by server"
    )
    # payment_processor_id = models.CharField(
    #     max_length=255, unique=True, null=True,  # Ensure unique PSP IDs
    #     help_text="Unique transaction ID from the payment gateway."
    # )
    payment_method = models.CharField(
        max_length=50, null=True, blank=True,
        help_text="Method used for payment (e.g., 'card', 'bank_transfer', 'wallet')."
    )

    # --- Generic Foreign Keys for Source ---
    # Points to CustomerProfile, DriverProfile, Restaurant, or potentially a 'Platform' content type
    source_content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='source_transactions_%(class)s') # Added %(class)s to avoid reverse accessor clashes
    source_object_id = models.UUIDField(null=True, blank=True,)
    source_entity = GenericForeignKey('source_content_type', 'source_object_id')

    # --- Generic Foreign Keys for Destination ---
    # Points to CustomerProfile, DriverProfile, Restaurant, or potentially a 'Platform' content type
    destination_content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True,
                                                 related_name='destination_transactions_%(class)s') # Added %(class)s
    destination_object_id = models.UUIDField(null=True, blank=True)
    destination_entity = GenericForeignKey('destination_content_type', 'destination_object_id')

    notes = models.TextField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True,
                                     help_text="Error message if the transaction failed.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Transaction"
        verbose_name_plural = "Transactions"
        ordering = ['-transaction_date']
        indexes = [
            models.Index(fields=['order']),
            models.Index(fields=['transaction_type']),
            models.Index(fields=['status']),
            models.Index(fields=['source_content_type', 'source_object_id']),
            models.Index(fields=['destination_content_type', 'destination_object_id']),
            models.Index(fields=['transaction_date']),
        ]

    def __str__(self):
        source_str = "Platform"
        if self.source_entity_type and self.source_object_id:
            # Safely get model name, handle potential missing content type or object
            try:
                source_model_name = self.source_entity_type.model.capitalize()
                source_str = f"{source_model_name} {self.source_object_id}"
            except ContentType.DoesNotExist:
                source_str = f"Unknown Source Type (ID: {self.source_object_id})"
        elif self.source_entity_type is None and self.source_object_id is None:
            # This case implies 'Platform' if source_entity_type and source_object_id are both null
            # You might define a specific ContentType for 'Platform' if you want explicit GFK links to it.
            source_str = "Platform"

        dest_str = "Platform"
        if self.destination_entity_type and self.destination_object_id:
            try:
                dest_model_name = self.destination_entity_type.model.capitalize()
                dest_str = f"{dest_model_name} {self.destination_object_id}"
            except ContentType.DoesNotExist:
                dest_str = f"Unknown Destination Type (ID: {self.destination_object_id})"
        elif self.destination_entity_type is None and self.destination_object_id is None:
            dest_str = "Platform"


        return (f"Transaction {self.id} ({self.transaction_type}) from {source_str} "
                f"to {dest_str} - {self.amount} {self.currency} - {self.status}")