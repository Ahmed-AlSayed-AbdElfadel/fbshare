"""Image rules (Pillow only): work-area crop, stability with video excluded (155-156), monitor encoding (123-127, 136)."""
import hashlib, io
from PIL import Image

def crop_work(img, box):
    """Req 119/136/156: only the work area leaves the program."""
    return img.crop(box)

def mask_regions(img, regions):
    """Blank out video/notification regions (req 156, 125) so they can never count as change or be sent."""
    im = img.copy()
    for (x0, y0, x1, y1) in regions: im.paste((0, 0, 0), (x0, y0, x1, y1))
    return im

def signature(img, grid=16, levels=8):
    """Coarse, noise-tolerant signature of the work area (grayscale grid, quantized)."""
    g = img.convert("L").resize((grid, grid), Image.BILINEAR)
    q = 256 // levels
    return bytes(v // q for v in g.tobytes())

def sig_close(a, b, max_cells=6):
    return a is not None and b is not None and len(a) == len(b) and sum(1 for x, y in zip(a, b) if abs(x - y) > 1) <= max_cells

def work_signature(img, work_box, video_boxes):
    """Req 155: the signature covers the work area only; video boxes inside it are blanked first."""
    inner = [(max(0, x0 - work_box[0]), max(0, y0 - work_box[1]), x1 - work_box[0], y1 - work_box[1]) for x0, y0, x1, y1 in video_boxes]
    return signature(mask_regions(crop_work(img, work_box), inner))

def stable_pair(img1, img2, work_box, video_boxes):
    return sig_close(work_signature(img1, work_box, video_boxes), work_signature(img2, work_box, video_boxes))

def to_monitor_jpeg(img, width=480, quality=60):
    """Req 124: 480 px wide, JPEG q~60."""
    w, h = img.size; im = img.convert("RGB").resize((width, max(1, round(h * width / w))), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=quality, optimize=True); return buf.getvalue()

class MonitorBudget:
    """Req 123,127: ~1 in 10 sampled at random; daily hard cap 5 MB, target 1-1.5 MB (stop sampling once target max is reached)."""
    def __init__(self, rng, one_in=10, target_max=1.5 * 1e6, hard_max=5 * 1e6):
        self.rng, self.one_in, self.tmax, self.hmax, self.used = rng, one_in, target_max, hard_max, 0
    def should_send(self, has_notification_overlay, is_share_dialog):
        if has_notification_overlay or not is_share_dialog: return False         # req 125, 126
        if self.used >= self.tmax: return False
        return self.rng.randrange(self.one_in) == 0
    def add(self, nbytes):
        if self.used + nbytes > self.hmax: return False
        self.used += nbytes; return True

def digest(b): return hashlib.sha256(b).hexdigest()
