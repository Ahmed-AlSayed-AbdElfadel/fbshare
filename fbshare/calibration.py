"""Calibrated click boxes. Each element Ahmed clicks is stored as a RECTANGLE relative to the Chrome window
(dx, dy, w, h) plus a tiny 16x16 grayscale signature of that rectangle taken at calibration time.
Run time: every click lands on a random point INSIDE the rectangle (biased to the middle, never always the same pixel),
and the signature is compared with what is on screen right before the click. A difference = the screen changed = STOP."""
import json
import os
import random
import time

# key, optional, pixel-check, Arabic instruction (exact on-screen wording in quotes)
POINTS = [
    ("share", False, False,
     "افتح بوست الصفحة في كروم (من فوق، من غير سكرول). الزر: \"مشاركة\" (تحت البوست) في مكانه الطبيعي. "
     "البرنامج هيلاقي الزر بالنظر وقت التشغيل، والمربع ده بس بيحدد المنطقة الآمنة اللي مسموح للزر يكون فيها."),
    ("menu_group", True, True,
     "اضغط \"مشاركة\" بنفسك. لو ظهرت قايمة فيها خيار مشاركة في جروب (مثلا \"مشاركة في مجموعة\") اعمل عليه. "
     "لو مفيش قايمة وفتحت مباشرة شاشة اختيار الجروبات اكتب s واضغط Enter للتخطي."),
    ("search", False, True,
     "افتح شاشة اختيار الجروبات (\"مشاركة مع\"). الخانة: \"بحث\"."),
    ("result1", False, False,
     "اكتب اسم أي جروب في خانة \"بحث\". أول نتيجة تظهر (الصف الأول بتاع الجروب)."),
    ("next", True, True,
     "اختار الجروب الأول بنفسك (علامة صح). الزر الأزرق: \"التالي\". لو مفيش زر \"التالي\" عندك اكتب s واضغط Enter للتخطي."),
    ("caption", False, True,
     "بعد \"التالي\" (أو بعد اختيار الجروب لو مفيش \"التالي\") هتظهر شاشة المعاينة. المربع اللي بتكتب فيه الكلام فوق البوست."),
    ("post", False, True,
     "في نفس شاشة المعاينة: الزر الأزرق \"نشر\". ممنوع تضغط عليه. بس حط الماوس عليه."),
]
NAMES = [p[0] for p in POINTS]
SIG_N = 16
MIN_W, MIN_H = 30, 16      # smaller than this is almost certainly "icon only", not the whole button


def pick_in_box(box, rng):
    """Random point (x, y) inside box=(x, y, w, h): biased to the centre, never further than 40% of the size from it."""
    x, y, w, h = box
    out = []
    for lo, size in ((x, w), (y, h)):
        c = lo + size / 2.0
        d = max(-size * 0.40, min(size * 0.40, rng.gauss(0, size * 0.20)))
        out.append(c + d)
    return tuple(out)


class Calibration:
    def __init__(self, data):
        self.data = data

    # ---- persistence
    @classmethod
    def load(cls, path):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except FileNotFoundError:
            return None
        if d.get("version") != 1 or "window" not in d or "points" not in d:
            raise ValueError("calibration.json is not valid: run calibrate again")
        for name, optional, _, _ in POINTS:
            if not optional and name not in d["points"]:
                raise ValueError(f"calibration.json is missing '{name}': run calibrate again")
        return cls(d)

    def save(self, path):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)

    def fingerprint(self):
        """Stable id of THIS calibration (boxes, fingerprints, window size). A new calibration = a new id."""
        import hashlib
        return hashlib.sha256(json.dumps(self.data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

    # ---- queries
    def has(self, name):
        return name in self.data["points"]

    def box(self, name):
        return tuple(self.data["points"][name]["box"])

    def check_pixels(self, name):
        return bool(self.data["points"][name].get("check", True))

    def check_window(self, rect):
        """rect = (left, top, w, h). The SIZE must equal the calibrated size (position may differ: boxes are relative)."""
        w, h = self.data["window"]["w"], self.data["window"]["h"]
        if (rect[2], rect[3]) != (w, h):
            raise ValueError(f"Chrome window size is {rect[2]}x{rect[3]} but calibration was {w}x{h}")

    def pick(self, name, rng):
        """Random offset (dx, dy) relative to the window, always inside the box, biased to the centre, never fixed."""
        return pick_in_box(self.box(name), rng)

    def share_region(self, k):
        """Window-relative area (x0, y0, x1, y1) in which a vision-found Share button is accepted: the calibrated [share]
        box (at least 60x24) enlarged k times around its centre."""
        x, y, w, h = self.box("share")
        cx, cy = x + w / 2.0, y + h / 2.0
        bw, bh = max(w, 60) * k, max(h, 24) * k
        return (cx - bw / 2.0, cy - bh / 2.0, cx + bw / 2.0, cy + bh / 2.0)

    def sig_diff(self, name, sig):
        ref = self.data["points"][name]["sig"]
        if not sig or len(sig) != len(ref):
            return 255.0
        return sum(abs(a - b) for a, b in zip(ref, sig)) / float(len(ref))


def _wait(seconds, sleep, out):
    for left in range(seconds, 0, -1):
        out(f"   ... {left}")
        sleep(1)


def run_calibrate(be, path="calibration.json", ask=input, sleep=time.sleep, out=print, seconds=6):
    """Interactive. be needs position(), chrome_rect_any(), region_signature(x, y, w, h)."""
    out("=== معايرة fbshare ===")
    out("شغل البرنامج من Windows Terminal (مش CMD القديم) عشان العربي يظهر صح.")
    out("اقفل أي إشعارات. كروم يكون ماكسيمايز وزوم 100%. ماتحركش النافذة طول المعايرة.")
    if ask("الزوم 100% ؟ اكتب نعم واضغط Enter: ").strip() not in ("نعم", "yes", "y", "Y"):
        out("اضبط الزوم 100% (Ctrl+0) وشغل الأمر تاني.")
        return None
    window = None
    points = {}
    for name, optional, check, text in POINTS:
        while True:
            out("")
            out(f"--- [{name}] {text}")
            corners = []
            skipped = False
            for label in ("الركن العلوي الشمال (فوق-شمال) للعنصر", "الركن السفلي اليمين (تحت-يمين) للعنصر"):
                ans = ask(f"اضغط Enter، وبعدها عندك {seconds} ثواني تحط الماوس على: {label} وماتحركوش: ").strip().lower()
                if optional and ans == "s":
                    skipped = True
                    break
                _wait(seconds, sleep, out)
                pos = be.position()
                rect = be.chrome_rect_any()
                corners.append((pos, rect))
                out(f"   اتسجل ({pos[0]}, {pos[1]})")
            if skipped:
                out(f"   اتخطى [{name}]")
                break
            (p1, r1), (p2, r2) = corners
            if r1 != r2 or (window is not None and (r1[2], r1[3]) != window):
                out("!! نافذة كروم اتحركت أو غيرت حجمها. ارجع النافذة زي ما كانت وكرر العنصر ده.")
                if window is None:
                    window = None
                continue
            if window is None:
                window = (r1[2], r1[3])
            if p2[0] < p1[0] or p2[1] < p1[1]:
                out("   ملاحظة: الركنين اتدخلوا بترتيب معكوس. اتصلح تلقائي، مفيش مشكلة.")
            x1, x2 = sorted((p1[0], p2[0]))
            y1, y2 = sorted((p1[1], p2[1]))
            w, h = x2 - x1, y2 - y1
            if w < 6 or h < 6:
                out("!! المربع صغير جدا. لازم الركنين مختلفين (أكبر من 6 بيكسل). كرر العنصر ده.")
                continue
            if w < MIN_W or h < MIN_H:
                out(f"!! تحذير: مربع [{name}] طلع {w}x{h} وده صغير. غالبا حطيت الماوس على الأيقونة بس مش على الزر كله.")
                if ask("اضغط Enter لو الزر فعلا صغير كده، أو اكتب r عشان تعيد العنصر ده: ").strip().lower() == "r":
                    continue
            if not (r1[0] <= x1 and x2 <= r1[0] + r1[2] and r1[1] <= y1 and y2 <= r1[1] + r1[3]):
                out("!! المربع خارج نافذة كروم. كرر العنصر ده.")
                continue
            try:
                sig = be.region_signature(x1, y1, w, h)
            except RuntimeError as e:
                out(f"!! مش قادر يصوّر الشاشة ({e}). لازم كروم يكون على الشاشة الرئيسية (Main display). كرر العنصر ده.")
                continue
            points[name] = {"box": [x1 - r1[0], y1 - r1[1], w, h], "sig": sig, "check": check}
            out(f"   تمام [{name}] مربع {w}x{h}")
            break
    cal = Calibration({"version": 1, "created": time.time(), "zoom": 100,
                       "window": {"w": window[0], "h": window[1]}, "points": points})
    cal.save(path)
    out("")
    out(f"اتحفظ {path}. الخطوة الجاية: python -m fbshare.main run  (تجريبي، مش هينشر).")
    return cal
