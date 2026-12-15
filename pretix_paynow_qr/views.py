from django.http import Http404, HttpResponse, HttpResponseNotAllowed
from pretix.base.models import Order

from . import lookup, qrimage, savejs, themecss


def _find_order(request, code, secret):
    if lookup.login_required(request.organizer):
        raise Http404()
    try:
        return request.event.orders.filter().select_related('event').get_with_secret_check(
            code=code, received_secret=secret, tag=None,
        )
    except Order.DoesNotExist:
        raise Http404()


def qr_png(request, order, secret, **kwargs):
    if request.method not in ('GET', 'HEAD'):
        return HttpResponseNotAllowed(['GET', 'HEAD'])
    found = _find_order(request, order, secret)
    info = lookup.pending_info(found)
    if info is None or not info['payload']:
        raise Http404()
    response = HttpResponse(qrimage.render_png(info['payload']), content_type='image/png')
    response['Cache-Control'] = 'no-store'
    response['X-Robots-Tag'] = 'noindex'
    if request.GET.get('download') == '1':
        response['Content-Disposition'] = 'attachment; filename="paynow-%s.png"' % info['reference']
    return response


def save_js(request, **kwargs):
    if request.method not in ('GET', 'HEAD'):
        return HttpResponseNotAllowed(['GET', 'HEAD'])
    response = HttpResponse(savejs.SCRIPT, content_type='application/javascript; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=3600'
    return response


def theme_css(request, **kwargs):
    if request.method not in ('GET', 'HEAD'):
        return HttpResponseNotAllowed(['GET', 'HEAD'])
    response = HttpResponse(themecss.CSS, content_type='text/css; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=3600'
    return response
