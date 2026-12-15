# pretix-paynow-qr

A [pretix](https://pretix.eu/) plugin that displays a Singapore PayNow EMVCo QR code (with fixed amount and order reference) on pending bank transfer orders.

## Features

- Generates EMVCo / SG.PAYNOW QR payloads with ACRA UEN validation, fixed amount (remaining `pending_sum`), and order reference (`<EVENT><CODE>`).
- Serves order-scoped PNG QR codes (`/<org>/<event>/paynow-qr/<order>/<secret>/qr.png`) with a mobile Save QR helper.
- Falls back to text instructions when a slug or merchant name cannot fit the PayNow QR specification.

## License

Apache-2.0 (see `LICENSE`).
