from . import paynow


def _rule(results, ok, name, fail_text, level='FAIL', ok_text=''):
    results.append(('PASS', name, ok_text) if ok else (level, name, fail_text))


def evaluate(facts, expect_test_mode=False, now=None, expect_uen=None):
    f = facts
    results = []
    get = f.get

    _rule(results, get('plugin_on_event') is True, 'plugin is on for the event',
          'the PayNow QR plugin is not switched on for this event: Settings > Plugins')
    on_event, on_org = get('banktransfer_on_event') is True, get('banktransfer_on_org') is True
    missing = [w for w, ok in (('event', on_event), ('organizer', on_org)) if not ok]
    _rule(results, not missing, 'bank transfer is on for event and organizer',
          'bank transfer is a hybrid plugin and is off for the %s: switch it on there as well' % ' and '.join(missing))
    _rule(results, get('provider_offered') is True, 'bank transfer is offered at checkout',
          'checkout would say "no payment providers": bank transfer is not enabled or not allowed')

    try:
        paynow.validate_uen(get('uen'))
        uen_ok = True
    except paynow.PayNowError:
        uen_ok = False
    _rule(results, uen_ok, 'UEN is valid', 'the PayNow UEN is missing or its check letter is wrong')
    if expect_uen:
        same = uen_ok and paynow.validate_uen(get('uen')) == paynow.validate_uen(expect_uen)
        _rule(results, same, 'UEN is the expected one', 'the event pays a different UEN than the one this installer was made for')
    name = get('merchant_name')
    _rule(results, isinstance(name, str) and 1 <= len(name) <= 25 and all(' ' <= c <= '~' for c in name),
          'merchant name fits the QR', 'the merchant name must be 1 to 25 plain characters')
    _rule(results, get('currency') == 'SGD', 'currency is SGD', 'PayNow only works in SGD, this event uses %s' % get('currency'))
    _rule(results, paynow.build_reference(get('slug'), 'ABCDE') is not None, 'slug gives a safe reference',
          'this event slug (dots, or too long) cannot make a payment reference: create the event with a short plain slug')

    _rule(results, get('live') is True, 'shop is live', 'the shop is not live: buyers cannot open it')
    testmode = get('testmode') is True
    if expect_test_mode:
        _rule(results, testmode, 'test mode matches the event kind', 'this is a demo event and must stay in test mode')
    else:
        _rule(results, not testmode, 'test mode matches the event kind',
              'test mode is ON: every order sold now is a test order that may be deleted')

    date_from, p_start, p_end = get('date_from'), get('presale_start'), get('presale_end')
    _rule(results, date_from is not None and date_from > now, 'event is in the future',
          'the event date is in the past or missing', level='WARN' if expect_test_mode else 'FAIL')
    _rule(results, p_end is None or p_end > now, 'presale has not ended', 'ticket sales have already ended')
    _rule(results, p_start is None or p_start <= now, 'sales are open', 'sales have not opened yet: buyers see "not started"', level='WARN')
    _rule(results, get('timezone') == 'Asia/Singapore', 'timezone is Asia/Singapore',
          'event timezone is %s: door and sales times will read wrong' % get('timezone'), level='WARN')

    items = [i for i in (get('items') or []) if i.get('active')]
    for i in items:
        if i.get('problem') is None and i.get('quota_size') is not None and i['quota_size'] <= 0:
            i['problem'] = 'quota sold out'
    _rule(results, any((i.get('price') or 0) > 0 and not i.get('problem') for i in items), 'a paid ticket exists',
          'no active ticket that people can buy has a price above zero')
    unbuyable = ['%s (%s)' % (i['name'], i['problem']) for i in items if i.get('problem')]
    _rule(results, not unbuyable, 'every ticket can be bought', 'cannot be bought: %s' % ', '.join(unbuyable))
    allows = get('provider_allows')
    _rule(results, allows is True, 'bank transfer accepts the ticket price',
          'bank transfer refuses the ticket total or its date window has passed' if allows is False else 'could not test the bank transfer limits',
          level='FAIL' if allows is False else 'WARN')

    _rule(results, 'refund' in (get('bank_details_text') or '').lower(), 'refund rule is shown',
          'the payment text on the shop does not mention refunds', level='WARN')
    _rule(results, get('smtp_custom') is True or get('smtp_global') is True, 'ticket emails are set up',
          'no mail transport is set: buyers will not receive any email', level='WARN')
    _rule(results, get('cron_recent') is True, 'pretix cron ran in the last 12 hours',
          'pretix cron has not run recently: unpaid orders will not expire', level='WARN')
    return results


def failed(results):
    return any(level == 'FAIL' for level, _, _ in results)


def render(results):
    lines = ['%-5s %s%s' % (level, name, ': ' + detail if detail and level != 'PASS' else '') for level, name, detail in results]
    lines.append('EVENT CHECK FAILED' if failed(results) else 'EVENT CHECK OK')
    return '\n'.join(lines)


QUOTA_OK = 100


def _channel_problem(thing):
    if thing.all_sales_channels:
        return None
    return None if thing.limit_sales_channels.filter(identifier='web').exists() else 'not sold on the web'


def _window_problem(thing, now):
    if (thing.available_from and thing.available_from > now) or (thing.available_until and thing.available_until < now):
        return 'sale window over'
    return None


def _quota_problem(thing, no_quota_reason):
    quotas = list(thing.quotas.all())
    if not quotas:
        return no_quota_reason
    if any(q.closed for q in quotas):
        return 'quota closed'
    code = thing.check_quotas(fail_on_no_quotas=True, trust_parameters=True)[0]
    return None if code >= QUOTA_OK else 'quota sold out'


def _item_facts(item, now):
    problem = None
    if item.require_voucher:
        problem = 'voucher only'
    elif not item.is_available(now):
        problem = 'sale window over'
    else:
        problem = _channel_problem(item)
    if problem is None:
        if item.has_variations:
            variations = list(item.variations.filter(active=True))
            if not variations:
                problem = 'no active variation'
            for variation in variations:
                problem = _window_problem(variation, now) or _channel_problem(variation) or _quota_problem(variation, 'variation without quota')
                if problem is None:
                    break
        else:
            problem = _quota_problem(item, 'no quota')
    sizes = [q.size for q in item.quotas.all()]
    price = item.default_price
    if item.has_variations:
        price = max([v.default_price or price for v in item.variations.all()] or [price])
    return {'name': str(item.name), 'price': price, 'active': item.active, 'problem': problem,
            'quota_size': None if any(x is None for x in sizes) else sum(sizes)}


def _provider_allows(offered, items):
    from decimal import Decimal

    if offered is None:
        return None
    prices = [Decimal(i['price']) for i in items if i['active'] and not i['problem'] and (i['price'] or 0) > 0]
    if not prices:
        return None
    try:
        if not offered._is_available_by_time(cart_id=None):
            return False
        low, high = offered.settings.get('_total_min'), offered.settings.get('_total_max')
        for price in prices:
            if high is not None and price > Decimal(high):
                return False
            if low is not None and price < Decimal(low):
                return False
    except Exception:
        return None
    return True


def gather(event):
    from django.conf import settings
    from django.core.cache import cache
    from django.utils.timezone import now

    org = event.organizer
    offered = event.get_payment_providers().get('banktransfer')
    items = []
    for item in event.items.all():
        items.append(_item_facts(item, now()))
    provider_allows = _provider_allows(offered, items)
    bank_text = event.settings.get('payment_banktransfer_bank_details')
    return {
        'slug': event.slug, 'currency': event.currency, 'testmode': event.testmode, 'live': event.live,
        'plugin_on_event': 'pretix_paynow_qr' in event.get_plugins(),
        'banktransfer_on_event': 'pretix.plugins.banktransfer' in event.get_plugins(),
        'banktransfer_on_org': 'pretix.plugins.banktransfer' in org.get_plugins(),
        'provider_offered': offered is not None and bool(offered.is_enabled), 'provider_allows': provider_allows,
        'uen': event.settings.get('paynow_uen'), 'merchant_name': event.settings.get('paynow_merchant_name'),
        'date_from': event.date_from, 'presale_start': event.presale_start, 'presale_end': event.presale_end,
        'timezone': event.settings.get('timezone'),
        'items': items,
        'bank_details_text': str(bank_text or ''),
        'smtp_custom': bool(event.settings.get('smtp_use_custom', as_type=bool)),
        'smtp_global': bool(settings.EMAIL_HOST) and settings.EMAIL_HOST != 'localhost',
        'cron_recent': bool(cache.get('pretix_runperiodic_executed')),
    }


def run(org_slug, event_slug, expect_test_mode=False, expect_uen=None):
    from django.utils.timezone import now
    from django_scopes import scopes_disabled
    from pretix.base.models import Event

    with scopes_disabled():
        event = Event.objects.select_related('organizer').get(organizer__slug=org_slug, slug=event_slug)
        results = evaluate(gather(event), expect_test_mode=expect_test_mode, now=now(), expect_uen=expect_uen)
    return results
