from functools import lru_cache
import io

TARGET_PIXELS = 1000
QUIET_ZONE_MODULES = 4


def build_qr(payload):
    import qrcode
    from qrcode.constants import ERROR_CORRECT_M

    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=QUIET_ZONE_MODULES, box_size=1)
    qr.add_data(payload)
    qr.make(fit=True)
    return qr


@lru_cache(maxsize=256)
def render_png(payload):
    from qrcode.image.pil import PilImage

    qr = build_qr(payload)
    modules = len(qr.get_matrix())
    qr.box_size = max(1, TARGET_PIXELS // modules)
    image = qr.make_image(image_factory=PilImage, fill_color='black', back_color='white')
    out = io.BytesIO()
    image.save(out, format='PNG')
    return out.getvalue()
