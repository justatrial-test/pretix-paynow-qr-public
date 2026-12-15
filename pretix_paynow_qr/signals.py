import hashlib
import logging
from django.dispatch import receiver
from django.utils.safestring import mark_safe
from pretix.base.settings import settings_hierarkey
from pretix.multidomain.urlreverse import eventreverse
from pretix.presale.signals import order_info_top

from . import block, lookup, savejs

logger = logging.getLogger(__name__)

settings_hierarkey.add_default('paynow_uen', '', str)
settings_hierarkey.add_default('paynow_merchant_name', 'After Hours Slow House', str)


@receiver(order_info_top, dispatch_uid='pretix_paynow_qr_order_info_top')
def paynow_order_info(sender, order, request=None, **kwargs):
    info = lookup.pending_info(order)
    if info is None:
        return ''
    qr_url = js_url = None
    if info['payload'] and not lookup.login_required(order.event.organizer):
        try:
            qr_url = eventreverse(order.event, 'plugins:pretix_paynow_qr:qr', kwargs={'order': order.code, 'secret': order.secret})
            js_url = eventreverse(order.event, 'plugins:pretix_paynow_qr:save_js') + '?v=' + hashlib.sha256(savejs.SCRIPT.encode()).hexdigest()[:12]
        except Exception:
            logger.exception('PayNow QR image link could not be built for order %s, drawing the QR on the page instead', order.code)
            qr_url = js_url = None
    return mark_safe(block.render_info(info, order.testmode, qr_url=qr_url, js_url=js_url))
