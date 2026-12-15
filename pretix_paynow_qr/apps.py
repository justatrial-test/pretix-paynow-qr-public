from django.utils.translation import gettext_lazy as _
from pretix.base.plugins import PluginConfig

from . import __version__


class PluginApp(PluginConfig):
    default = True
    name = 'pretix_paynow_qr'
    verbose_name = _('PayNow QR')

    class PretixPluginMeta:
        name = _('PayNow QR')
        author = 'AHSH'
        version = __version__
        category = 'PAYMENT'
        visible = True
        description = _('Shows a PayNow QR code with the amount and order reference on pending bank transfer orders.')
        compatibility = 'pretix>=2026.10.0'
        settings_links = []
        navigation_links = []

    def ready(self):
        from . import signals  # noqa: F401
