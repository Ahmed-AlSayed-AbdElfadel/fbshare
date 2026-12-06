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

# Copy 14: the shape gate is a blank detector, nothing more. A real row measured on the laptop came in at ink 0.037
# and span 0.23 (a short group name in a wide row), so a floor at 0.01 and a 0.35 span floor refused a valid row and
# made the gate depend on the group's name again. The only numbers left are "there is some ink" and "it is not one
# solid fill"; which group the row is, and whether it is rich enough, is the two reads' job.
ROW_INK_MIN, ROW_INK_MAX = 0.005, 0.98


def row_ok(img, box):
    """The req 148 blank detector of `anchors.verify_shape`, applied to ANY box (copy 19: a row derived from the
    calibrated pitch). Returns (ok, ink, span, levels) so the caller can log the same numbers."""
    ink, span, levels = row_shape(img.crop(tuple(box)))
    return (ROW_INK_MIN <= ink <= ROW_INK_MAX), ink, span, levels


def row_shape(img, dark=200):
    """Req 152 (copy 13, narrowed in copy 14): how much ink a region holds, without reading it. Returns (ink, span, levels).

    ink = the share of the crop that is ink, span = the share of columns that hold any ink, levels = how many
    different column ink heights the crop has. Only `ink` decides anything (`verify_shape`): span and levels are
    recorded in the log as evidence, because a real row can be as sparse as ink 0.037 / span 0.23, and a gate built
    on richness would refuse a short group name. Nothing here looks at what the pixels say."""
    g = img.convert("L")
    w, h = g.size
    if not w or not h:
        return 0.0, 0.0, 0
    px = g.load()
    counts = []
    for x in range(w):
        n = 0
        for y in range(h):
            if px[x, y] < dark:
                n += 1
        counts.append(n)
    ink = sum(counts) / float(w * h)
    span = sum(1 for n in counts if n) / float(w)
    return ink, span, len(set(counts))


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
