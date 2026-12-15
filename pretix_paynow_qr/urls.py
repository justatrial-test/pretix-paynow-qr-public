from pretix.multidomain import event_url

from . import views

event_patterns = [
    event_url(r'^paynow-qr/(?P<order>[A-Za-z0-9]+)/(?P<secret>[A-Za-z0-9]+)/qr\.png$', views.qr_png, name='qr', require_live=False),
    event_url(r'^paynow-qr/save\.js$', views.save_js, name='save_js', require_live=False),
    event_url(r'^paynow-qr/theme\.css$', views.theme_css, name='theme_css', require_live=False),
]
