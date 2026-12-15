import html
import re
import time
from collections import namedtuple

Page = namedtuple('Page', 'status path body')
Order = namedtuple('Order', 'code secret path body')

CSRF_RE = re.compile(r'name="csrfmiddlewaretoken"\s+value="([^"]+)"')
ITEM_INPUT_RE = re.compile(r'name="item_(\d+)"')
ORDER_PATH_RE = re.compile(r'/order/([A-Za-z0-9]+)/([A-Za-z0-9]+)/')
BUSY_RE = re.compile(r'We are processing your request')
ALERT_RE = re.compile(r'class="[^"]*alert-danger[^"]*"[^>]*>(.*?)</div>', re.S)


class JourneyError(Exception):
    pass


def _text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()


class Journey:
    def __init__(self, transport, base, item_name, email='paynow-test@example.com', provider='banktransfer',
                 pause=None, max_polls=60):
        self.t, self.base, self.item_name, self.email, self.provider = transport, base, item_name, email, provider
        self.pause, self.max_polls = pause or (lambda: time.sleep(1)), max_polls
        self._token = None

    def _require(self, page, step):
        if page.status != 200:
            raise JourneyError('%s: the shop answered %s' % (step, page.status))
        alert = ALERT_RE.search(page.body)
        if alert:
            raise JourneyError('%s: the shop says: %s' % (step, _text(alert.group(1))))
        found = CSRF_RE.search(page.body)
        if found:
            self._token = found.group(1)
        return page

    def _finish(self, page, step='add to cart'):
        polls = 0
        while page.status == 200 and BUSY_RE.search(page.body):
            if polls >= self.max_polls:
                raise JourneyError('%s: the shop never finished processing the request after %d checks' % (step, polls))
            polls += 1
            self.pause()
            page = self.t.get(page.path)
        return page

    def _data(self, **fields):
        data = {'csrfmiddlewaretoken': self._token} if self._token else {}
        data.update(fields)
        return data

    def _item_field(self, body):
        previous_end = 0
        for match in ITEM_INPUT_RE.finditer(body):
            if self.item_name in _text(body[previous_end:match.start()]):
                return 'item_' + match.group(1)
            previous_end = match.end()
        raise JourneyError('open shop: no ticket called "%s" on the page' % self.item_name)

    def walk_to_payment(self):
        shop = self._require(self.t.get(self.base), 'open shop')
        field = self._item_field(shop.body)
        self._require(self._finish(self.t.post(self.base + 'cart/add', self._data(**{field: '1'}))), 'add to cart')
        self._require(self.t.get(self.base + 'checkout/start'), 'start checkout')
        questions = self.t.post(self.base + 'checkout/questions/', self._data(email=self.email, email_repeat=self.email))
        payment = self._require(questions, 'your information')
        if 'value="%s"' % self.provider not in payment.body:
            raise JourneyError('payment step: %s is not offered (%s)' % (
                'bank transfer' if self.provider == 'banktransfer' else self.provider,
                _text(re.sub(r'<script.*?</script>', '', payment.body, flags=re.S))[:200] or 'empty page'))
        return payment

    def place_order(self):
        self.walk_to_payment()
        self._require(self.t.post(self.base + 'checkout/payment/', self._data(payment=self.provider)), 'choose payment')
        done = self._require(self._finish(self.t.post(self.base + 'checkout/confirm/', self._data(confirm_terms='on')), 'place order'), 'place order')
        found = ORDER_PATH_RE.search(done.path)
        if not found:
            raise JourneyError('place order: did not end on an order page, ended on %s' % done.path)
        return Order(found.group(1), found.group(2), done.path.split('?')[0], done.body)
