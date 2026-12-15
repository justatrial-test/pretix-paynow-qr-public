import logging
from datetime import date

from pretix.base.models import Order, OrderPayment

from . import block

logger = logging.getLogger(__name__)


def pending_info(order, today=None):
    if order.status != Order.STATUS_PENDING:
        return None
    states = [OrderPayment.PAYMENT_STATE_CREATED, OrderPayment.PAYMENT_STATE_PENDING]
    confirmed = getattr(OrderPayment, 'PAYMENT_STATE_CONFIRMED', None)
    if confirmed is not None:
        states.append(confirmed)
    payment = order.payments.filter(
        provider='banktransfer',
        state__in=tuple(states),
    ).order_by('-pk').first()
    if payment is None:
        return None
    event = order.event
    pending_sum = getattr(order, 'pending_sum', None)
    info = block.compute(
        currency=event.currency,
        amount=pending_sum if pending_sum is not None else payment.amount,
        order_pending=True,
        event_slug=event.slug,
        order_code=order.code,
        full_code=order.full_code,
        uen=event.settings.get('paynow_uen'),
        merchant_name=event.settings.get('paynow_merchant_name'),
        today=today or date.today(),
    )
    if info is None:
        logger.warning('PayNow QR not shown for order %s: UEN or order data is not usable', order.code)
    return info


def login_required(organizer):
    settings = organizer.settings
    return bool(settings.get('customer_accounts', as_type=bool) and settings.get('customer_accounts_require_login_for_order_access', as_type=bool))
