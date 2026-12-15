import json
from html import escape

CSS_ID = 'paynow-qr'


def money_text(currency, amount):
    if currency == 'SGD':
        return 'S$%.2f' % amount
    return '%.2f %s' % (amount, currency)


def _script(payload):
    data = json.dumps(payload).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return (
        '<script type="application/json" data-size="220" data-replace-with-qr '
        'data-desc="paynow qr code for this order">%s</script>' % data
    )


def _image_column(qr_url, js_url, reference):
    e = escape
    script = '<script src="%s" defer></script>' % e(js_url) if js_url else ''
    return (
        '<div class="col-md-5 col-xs-12 text-center" role="figure">'
        '<img class="img-responsive center-block" src="%s" width="220" height="220" alt="paynow qr code for this order">'
        '<p><a class="btn btn-default" href="%s?download=1" download="paynow-%s.png" data-paynow-save>save qr code</a></p>%s</div>'
    ) % (e(qr_url), e(qr_url), e(reference), script)


def render_block(payload, amount_text, reference, uen, merchant_name, test_mode, qr_url=None, js_url=None):
    e = escape
    if payload and qr_url:
        qr = _image_column(qr_url, js_url, reference)
    elif payload:
        qr = '<div class="col-md-5 col-xs-12 text-center" role="figure">%s</div>' % _script(payload)
    else:
        qr = ''
    steps = (
        'scan the qr code with your banking app.'
        if payload else
        'open your banking app, choose paynow, pay to the uen below and type the reference exactly.'
    )
    test = (
        '<p class="alert alert-warning">test mode.</p>'
        if test_mode else ''
    )
    return (
        '<div class="panel panel-primary" id="%s"><div class="panel-heading"><h3 class="panel-title">pay with paynow</h3></div>'
        '<div class="panel-body">%s<div class="row">%s<div class="%s col-xs-12"><p>%s</p><dl class="dl-horizontal">'
        '<dt>amount</dt><dd><strong>%s</strong></dd>'
        '<dt>reference</dt><dd><strong>%s</strong></dd>'
        '<dt>pay to</dt><dd>%s (UEN %s)</dd></dl>'
        '<p class="text-muted">if your app doesn\'t fill in the reference, type it exactly as shown. '
        'we\'ll email your ticket once the payment arrives. please save a screenshot of your paynow receipt and keep your reference as proof of purchase.</p></div></div></div></div>'
    ) % (CSS_ID, test, qr, 'col-md-7' if payload else 'col-md-12', e(steps), e(amount_text), e(reference), e(merchant_name), e(uen))


def compute(currency, amount, order_pending, event_slug, order_code, full_code, uen, merchant_name, today):
    from . import paynow
    if not order_pending or currency != 'SGD' or amount is None or amount <= 0:
        return None
    try:
        uen = paynow.validate_uen(uen)
    except paynow.PayNowError:
        return None
    reference = paynow.build_reference(event_slug, order_code)
    payload = None
    if reference:
        try:
            payload = paynow.build_payload(uen, amount, reference, merchant_name, expiry=paynow.default_expiry(today))
        except paynow.PayNowError:
            payload = None
    return {
        'uen': uen, 'merchant_name': merchant_name, 'reference': reference, 'payload': payload,
        'shown_reference': reference or full_code, 'amount_text': money_text(currency, amount),
    }


def render_info(info, test_mode, qr_url=None, js_url=None):
    return render_block(info['payload'], info['amount_text'], info['shown_reference'], info['uen'],
                        info['merchant_name'], test_mode, qr_url=qr_url, js_url=js_url)


def build_block(currency, amount, order_pending, event_slug, order_code, full_code, uen, merchant_name, test_mode, today,
                qr_url=None, js_url=None):
    info = compute(currency, amount, order_pending, event_slug, order_code, full_code, uen, merchant_name, today)
    if info is None:
        return ''
    return render_info(info, test_mode, qr_url=qr_url, js_url=js_url)
