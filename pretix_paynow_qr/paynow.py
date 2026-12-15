import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


class PayNowError(ValueError):
    pass


OTHER_ENTITY_TYPES = frozenset((
    'CC', 'CD', 'CH', 'CL', 'CM', 'CP', 'CS', 'CX', 'DP', 'FB', 'FC', 'FM', 'FN', 'GA', 'GB', 'GS', 'HS', 'LL',
    'LP', 'MB', 'MC', 'MD', 'MH', 'MM', 'MQ', 'NB', 'NR', 'PA', 'PB', 'PF', 'RF', 'RP', 'SM', 'SS', 'TC', 'TU',
    'VH', 'XL',
))
OTHER_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWX0123456789'
MAX_AMOUNT = Decimal('999999.99')
REFERENCE_RE = re.compile(r'^[A-Za-z0-9]{1,25}$')
SLUG_RE = re.compile(r'^[A-Za-z0-9-]+$')


def crc16(data):
    crc = 0xFFFF
    for byte in data.encode('ascii'):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return '%04X' % crc


def validate_uen(value):
    if not isinstance(value, str):
        raise PayNowError('UEN is missing')
    uen = ''.join(value.split()).upper()
    if len(uen) not in (9, 10) or not uen.isascii():
        raise PayNowError('UEN must be 9 or 10 characters')
    if len(uen) == 9:
        if not (uen[:-1].isdigit() and uen[-1].isalpha()):
            raise PayNowError('UEN format is wrong')
        weights = (10, 4, 9, 3, 8, 2, 7, 1)
        if uen[-1] != 'XMKECAWLJDB'[sum(int(n) * w for n, w in zip(uen, weights)) % 11]:
            raise PayNowError('UEN check letter is wrong')
    elif uen[0].isdigit():
        if not uen[:-1].isdigit():
            raise PayNowError('UEN format is wrong')
        if uen[:4] > str(datetime.now().year):
            raise PayNowError('UEN year is in the future')
        weights = (10, 8, 6, 4, 9, 7, 5, 3, 1)
        if uen[-1] != 'ZKCMDNERGWH'[sum(int(n) * w for n, w in zip(uen, weights)) % 11]:
            raise PayNowError('UEN check letter is wrong')
    else:
        if uen[0] not in 'RST' or not uen[1:3].isdigit() or uen[3:5] not in OTHER_ENTITY_TYPES or not uen[5:-1].isdigit():
            raise PayNowError('UEN format is wrong')
        if uen[0] == 'T' and uen[1:3] > str(datetime.now().year)[2:]:
            raise PayNowError('UEN year is in the future')
        weights = (4, 3, 5, 3, 10, 2, 2, 5, 7)
        total = sum(OTHER_ALPHABET.index(n) * w for n, w in zip(uen, weights) if n in OTHER_ALPHABET)
        if uen[-1] != OTHER_ALPHABET[(total - 5) % 11]:
            raise PayNowError('UEN check letter is wrong')
    return uen


def build_reference(event_slug, order_code):
    if not SLUG_RE.match(event_slug or '') or not re.match(r'^[A-Za-z0-9]+$', order_code or ''):
        return None
    ref = (event_slug.replace('-', '') + order_code).upper()
    return ref if REFERENCE_RE.match(ref) else None


def default_expiry(today, years=5):
    try:
        due = today.replace(year=today.year + years)
    except ValueError:
        due = today.replace(year=today.year + years, day=28)
    return due.strftime('%Y%m%d')


def _tlv(tag, value):
    if not 0 < len(value) <= 99:
        raise PayNowError('field %s has a bad length' % tag)
    return '%s%02d%s' % (tag, len(value), value)


def _amount(value):
    try:
        amount = Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        raise PayNowError('amount is not a number')
    if amount <= 0 or amount > MAX_AMOUNT:
        raise PayNowError('amount is out of range')
    return '%.2f' % amount


def build_payload(uen, amount, reference, merchant_name, editable=False, expiry=None):
    uen = validate_uen(uen)
    if not isinstance(reference, str) or not REFERENCE_RE.match(reference):
        raise PayNowError('reference must be 1 to 25 letters or digits')
    if not isinstance(merchant_name, str) or not 1 <= len(merchant_name) <= 25 or not all(' ' <= c <= '~' for c in merchant_name):
        raise PayNowError('merchant name must be 1 to 25 plain characters')
    if expiry is not None and not re.match(r'^\d{8}$', expiry):
        raise PayNowError('expiry must be YYYYMMDD')
    proxy = _tlv('00', 'SG.PAYNOW') + _tlv('01', '2') + _tlv('02', uen) + _tlv('03', '1' if editable else '0')
    if expiry:
        proxy += _tlv('04', expiry)
    body = (
        _tlv('00', '01') + _tlv('01', '12') + _tlv('26', proxy) + _tlv('52', '0000') + _tlv('53', '702') +
        _tlv('54', _amount(amount)) + _tlv('58', 'SG') + _tlv('59', merchant_name) + _tlv('60', 'Singapore') +
        _tlv('62', _tlv('01', reference)) + '6304'
    )
    return body + crc16(body)
