from django.contrib import admin
from django.utils.html import format_html, mark_safe
from django.urls import reverse
from django.utils import timezone
from django.db.models import Sum
from .models import Order, OrderItem, OrderItemOption, OrderItemChoices, DriverOrderAssignment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ('product', 'product_name', 'quantity', 'unit_price', 'total_price', 'special_instructions')
    readonly_fields = ('total_price',)
    
    def total_price(self, obj):
        if obj.quantity and obj.unit_price:
            return f"₦{obj.quantity * obj.unit_price:.2f}"
        return "₦0.00"
    total_price.short_description = 'Total'


class OrderItemOptionInline(admin.TabularInline):
    model = OrderItemOption
    extra = 0
    fields = ('option_name', 'price_impact')


class DriverOrderAssignmentInline(admin.TabularInline):
    model = DriverOrderAssignment
    extra = 0
    fields = ('driver', 'status', 'assigned_at', 'decision_at')
    readonly_fields = ('assigned_at', 'decision_at')


class OrderItemChoicesInline(admin.TabularInline):
    model = OrderItemChoices
    extra = 0
    fields = ('choice_name', 'choice_price_impact')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_id_link', 'customer_name', 'business_name', 'driver_name', 'is_assigned', 'status', 'status_badge',
        'payment_status_badge', 'total_amount_display', 
        'order_date_short', 'delivery_time_estimate'
    )
    list_filter = (
        'status', 'payment_status', 'payment_method', 'order_date', 
        'business', 'driver_cash_on_delivery', 'own_riders', 'is_test_order'
    )
    search_fields = (
        'pk', 'customer__user__first_name', 'customer__user__last_name',
        'customer__user__phone_number', 'business__name', 
        'driver__user__first_name', 'driver__user__last_name'
    )
    list_editable = ('status',)
    date_hierarchy = 'order_date'
    ordering = ('-order_date',)
    list_per_page = 25
    
    fieldsets = (
        ('Order Information', {
            'fields': (
                'customer', 'business', 'driver', 'is_assigned', 'delivery_address',
                'status', 'status_badge', 'payment_status', 'payment_status_badge', 'payment_method', 'own_riders'
            )
        }),
        ('Financial Details', {
            'fields': (
                'subtotal_amount', 'delivery_fee', 'service_fee', 'psp_fee',
                'discount', 'discount_amount', 'total_amount',
                'digital_payment_amount', 'cash_payment_amount', 'driver_cash_on_delivery',
                'financial_breakdown'
            )
        }),
        ('Delivery Information', {
            'fields': (
                'special_instructions', 'estimated_delivery_time', 'actual_delivery_time',
                'delivery_confirm_code'
            )
        }),
        ('Timestamps', {
            'fields': (
                'order_date', 'paid_at', 'accepted_at', 'assigned_at',
                'preparing_at', 'ready_at', 'picked_up_at', 'delivered_at',
                'failed_at', 'cancelled_at', 'cancelled_reason'
            ),
            'classes': ('collapse',)
        }),
        ('Testing & Metadata', {
            'fields': ('is_test_order', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    readonly_fields = (
        'created_at', 'updated_at', 'paid_at', 'accepted_at', 'assigned_at',
        'preparing_at', 'ready_at', 'picked_up_at', 'delivered_at', 'failed_at', 'cancelled_at',
        'financial_breakdown', 'status_badge', 'payment_status_badge'
    )
    
    inlines = [OrderItemInline, DriverOrderAssignmentInline]
    
    actions = ['mark_as_delivered', 'mark_as_cancelled', 'send_to_preparing', 'calculate_totals']
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related(
            'customer__user', 'business', 'driver__user', 'delivery_address', 'discount'
        ).prefetch_related('items')
    
    def order_id_link(self, obj):
        """Clickable order ID that links to detail view"""
        url = reverse('admin:orders_order_change', args=[obj.pk])
        return format_html('<a href="{}" style="font-weight: bold;">#{}</a>', url, obj.pk)
    order_id_link.short_description = 'Order ID'
    order_id_link.admin_order_field = 'pk'
    
    def customer_name(self, obj):
        """Display customer name with phone number"""
        if obj.customer and obj.customer.user:
            user = obj.customer.user
            name = user.get_full_name() or user.username
            phone = f" ({user.phone_number})" if user.phone_number else ""
            return f"{name}{phone}"
        return "N/A"
    customer_name.short_description = 'Customer'
    customer_name.admin_order_field = 'customer__user__first_name'
    
    def business_name(self, obj):
        """Display business name"""
        return obj.business.name if obj.business else "N/A"
    business_name.short_description = 'Business'
    business_name.admin_order_field = 'business__name'
    
    def driver_name(self, obj):
        """Display driver name or assignment status"""
        if obj.driver and obj.driver.user:
            user = obj.driver.user
            name = user.get_full_name() or user.username
            return name
        elif obj.status == Order.Status.PAID and not obj.is_assigned:
            return mark_safe('<span style="color: orange;">Looking for driver...</span>')
        return "Not assigned"
    driver_name.short_description = 'Driver'
    driver_name.admin_order_field = 'driver__user__first_name'
    
    def status_badge(self, obj):
        """Display status with color coding"""
        if not obj or not obj.pk:
            return "N/A"
            
        colors = {
            Order.Status.ORDER_CREATED: '#6c757d',    # gray
            Order.Status.PENDING: '#ffc107',          # yellow
            Order.Status.PENDING_PAYMENT: '#fd7e14',  # orange
            Order.Status.PAID: '#20c997',             # teal
            Order.Status.PREPARING: '#007bff',        # primary blue
            Order.Status.READY: '#6f42c1',            # purple
            Order.Status.ON_THE_WAY: '#e83e8c',       # pink
            Order.Status.DELIVERED: '#28a745',        # success green
            Order.Status.CANCELLED_BY_CUSTOMER: '#dc3545',  # danger red
            Order.Status.CANCELLED_BY_BUSINESS: '#dc3545',
            Order.Status.CANCELLED_BY_DRIVER: '#dc3545',
            Order.Status.CANCELLED_BY_SYSTEM: '#dc3545',
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; border-radius: 3px; font-size: 11px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    status_badge.admin_order_field = 'status'
    
    def payment_status_badge(self, obj):
        """Display payment status with color coding"""
        if not obj or not obj.pk:
            return "N/A"
            
        colors = {
            Order.PaymentStatus.PENDING: '#ffc107',  # yellow
            Order.PaymentStatus.PAID: '#28a745',     # green
            Order.PaymentStatus.FAILED: '#dc3545',   # red
            Order.PaymentStatus.REFUNDED: '#6c757d', # gray
        }
        color = colors.get(obj.payment_status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; border-radius: 3px; font-size: 11px;">{}</span>',
            color, obj.get_payment_status_display()
        )
    payment_status_badge.short_description = 'Payment'
    payment_status_badge.admin_order_field = 'payment_status'
    
    def total_amount_display(self, obj):
        """Display total amount with currency"""
        return f"₦{obj.total_amount:.2f}"
    total_amount_display.short_description = 'Total Amount'
    total_amount_display.admin_order_field = 'total_amount'
    
    def order_date_short(self, obj):
        """Display order date in short format"""
        if obj.order_date:
            return obj.order_date.strftime('%m/%d %H:%M')
        return "N/A"
    order_date_short.short_description = 'Date/Time'
    order_date_short.admin_order_field = 'order_date'
    
    def delivery_time_estimate(self, obj):
        """Show estimated vs actual delivery time"""
        if obj.delivered_at:
            return format_html('<span style="color: green;">Delivered: {}</span>', 
                             obj.delivered_at.strftime('%H:%M'))
        elif obj.estimated_delivery_time:
            now = timezone.now()
            if obj.estimated_delivery_time < now:
                return format_html('<span style="color: red;">Overdue: {}</span>', 
                                 obj.estimated_delivery_time.strftime('%H:%M'))
            else:
                return format_html('<span style="color: blue;">Est: {}</span>', 
                                 obj.estimated_delivery_time.strftime('%H:%M'))
        return "Not set"
    delivery_time_estimate.short_description = 'Delivery Time'
    
    def financial_breakdown(self, obj):
        """Display detailed financial breakdown"""
        if not obj or not obj.pk:
            return "Financial data available after saving."
            
        items_total = sum(item.quantity * item.unit_price for item in obj.items.all())
        
        return format_html(
            '<div class="financial-summary">'
            '<strong>Financial Breakdown:</strong><br>'
            'Items Subtotal: ₦{}<br>'
            'Delivery Fee: ₦{}<br>'
            'Service Fee: ₦{}<br>'
            'PSP Fee: ₦{}<br>'
            'Discount: -₦{}<br>'
            '<hr style="margin: 8px 0;">'
            '<strong>Total: ₦{}</strong><br>'
            '<br>'
            'Digital Payment: ₦{}<br>'
            'Cash Payment: ₦{}<br>'
            'Driver COD: {}'
            '</div>',
            f"{items_total:.2f}",
            f"{obj.delivery_fee:.2f}",
            f"{obj.service_fee:.2f}",
            f"{obj.psp_fee:.2f}",
            f"{obj.discount_amount:.2f}",
            f"{obj.total_amount:.2f}",
            f"{obj.digital_payment_amount:.2f}",
            f"{obj.cash_payment_amount:.2f}",
            'Yes' if obj.driver_cash_on_delivery else 'No'
        )
    financial_breakdown.short_description = 'Financial Summary'
    
    def mark_as_delivered(self, request, queryset):
        """Bulk action to mark orders as delivered"""
        count = 0
        from .services import handle_order_status_change
        for order in queryset.filter(status=Order.Status.ON_THE_WAY):
            handle_order_status_change(order.id, Order.Status.DELIVERED)
            count += 1
        self.message_user(request, f"{count} orders marked as delivered.")
    mark_as_delivered.short_description = "Mark selected orders as delivered"
    
    def mark_as_cancelled(self, request, queryset):
        """Bulk action to cancel orders"""
        count = 0
        from .services import handle_order_status_change
        target_orders = queryset.exclude(status__in=[
            Order.Status.DELIVERED, 
            Order.Status.CANCELLED_BY_CUSTOMER,
            Order.Status.CANCELLED_BY_BUSINESS,
            Order.Status.CANCELLED_BY_DRIVER,
            Order.Status.CANCELLED_BY_SYSTEM
        ])
        for order in target_orders:
            handle_order_status_change(order.id, Order.Status.CANCELLED_BY_SYSTEM)
            count += 1
        self.message_user(request, f"{count} orders cancelled.")
    mark_as_cancelled.short_description = "Cancel selected orders"
    
    def send_to_preparing(self, request, queryset):
        """Bulk action to move paid orders to preparing"""
        count = 0
        from .services import handle_order_status_change
        for order in queryset.filter(status=Order.Status.PAID):
            handle_order_status_change(order.id, Order.Status.PREPARING)
            count += 1
        self.message_user(request, f"{count} orders moved to preparing.")
    send_to_preparing.short_description = "Move to preparing"
    
    def calculate_totals(self, request, queryset):
        """Display financial summary for selected orders"""
        totals = queryset.aggregate(
            total_revenue=Sum('total_amount'),
            total_delivery_fees=Sum('delivery_fee'),
            total_service_fees=Sum('service_fee'),
            total_subtotal=Sum('subtotal_amount')
        )
        
        message = f"""
        Financial Summary for {queryset.count()} orders:
        - Total Revenue: ₦{totals['total_revenue'] or 0:.2f}
        - Delivery Fees: ₦{totals['total_delivery_fees'] or 0:.2f}
        - Service Fees: ₦{totals['total_service_fees'] or 0:.2f}
        - Food Subtotal: ₦{totals['total_subtotal'] or 0:.2f}
        """
        self.message_user(request, message)
    calculate_totals.short_description = "Calculate financial totals"
    
    class Media:
        css = {
            'all': ('admin/css/orders_admin.css',)
        }


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order_link', 'product', 'product_name', 'quantity', 'unit_price', 'total_price')
    list_filter = ('order__status',)
    search_fields = ('product_name', 'order__pk', 'product__name')
    inlines = [OrderItemOptionInline]
    
    def order_link(self, obj):
        url = reverse('admin:orders_order_change', args=[obj.order.pk])
        return format_html('<a href="#">Order #{}</a>', obj.order.pk)
    order_link.short_description = 'Order'
    
    def total_price(self, obj):
        return f"₦{obj.quantity * obj.unit_price:.2f}"
    total_price.short_description = 'Total'


@admin.register(OrderItemOption)
class OrderItemOptionAdmin(admin.ModelAdmin):
    list_display = ('order_item', 'option', 'option_name', 'price_impact')
    list_filter = ('option_name',)
    search_fields = ('option_name', 'order_item__order__pk')
    inlines = [OrderItemChoicesInline]


@admin.register(OrderItemChoices)
class OrderItemChoicesAdmin(admin.ModelAdmin):
    list_display = ('option', 'choice', 'choice_name', 'choice_price_impact')
    search_fields = ('choice_name', 'option__order_item__order__pk')


@admin.register(DriverOrderAssignment)
class DriverOrderAssignmentAdmin(admin.ModelAdmin):
    list_display = ('order_link', 'driver_name', 'status_badge', 'assigned_at', 'decision_at', 'response_time')
    list_filter = ('status', 'assigned_at', 'driver__user')
    search_fields = ('order__pk', 'driver__user__first_name', 'driver__user__last_name')
    date_hierarchy = 'assigned_at'
    
    def order_link(self, obj):
        url = reverse('admin:orders_order_change', args=[obj.order.pk])
        return format_html('<a href="#">Order #{}</a>', obj.order.pk)
    order_link.short_description = 'Order'
    
    def driver_name(self, obj):
        if obj.driver and obj.driver.user:
            return obj.driver.user.get_full_name() or obj.driver.user.username
        return "N/A"
    driver_name.short_description = 'Driver'
    
    def status_badge(self, obj):
        colors = {
            DriverOrderAssignment.DriverOrderStatus.PENDING: '#ffc107',
            DriverOrderAssignment.DriverOrderStatus.ACCEPTED: '#28a745',
            DriverOrderAssignment.DriverOrderStatus.REJECTED: '#dc3545',
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; border-radius: 3px; font-size: 11px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def response_time(self, obj):
        if obj.decision_at and obj.assigned_at:
            delta = obj.decision_at - obj.assigned_at
            seconds = delta.total_seconds()
            if seconds < 60:
                return f"{int(seconds)}s"
            else:
                return f"{int(seconds/60)}m {int(seconds%60)}s"
        elif obj.status == DriverOrderAssignment.DriverOrderStatus.PENDING:
            delta = timezone.now() - obj.assigned_at
            seconds = delta.total_seconds()
            if seconds < 60:
                return format_html('<span style="color: orange;">{}s pending</span>', int(seconds))
            else:
                return format_html('<span style="color: red;">{}m pending</span>', int(seconds/60))
        return "N/A"
    response_time.short_description = 'Response Time'