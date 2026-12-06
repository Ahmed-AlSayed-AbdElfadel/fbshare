"""Copy 24: the three fixes from Ahmed's copy 23 dry run, and the one assertion that moved.

1. The post URL was typed into the group search field. `ctrl+l` did not take the address bar while a Facebook dialog
   held the focus, so `open_url`'s keystrokes went into the dialog. `open_url` now closes any dialog with Escape,
   opens a fresh tab (whose address bar Chrome focuses itself), asks the Win32 focus which window has the keyboard,
   and refuses `address_bar_not_focused` instead of typing the URL into whatever the page has focused.
2. The group search was typed and trusted. Ahmed's log shows the list still unfiltered four to six seconds after the
   paste, so the run read Facebook's default list and reported `target_not_in_list` about a search that never
   happened. The paste now selects all, pastes twice with the clipboard still held, and every group logs whether the
   page's list actually changed (`search_rows changed=`), so that reason can never be misread again.
3. The Share button lives over playing video. The exact anchor refused twice on one post while the same box passed in
   between, so the control was there and the pixels inside it had moved. It now gets three looks with a pointer wake,
   and for `share_button` ONLY the gate also accepts a bright-glyph match. That is the one assertion that moved;
   `TWhatCompensatesIt` pins what still has to hold, and every other control still needs the exact match.

The tests below pin each of the three, every refusal path, and the compensation for the moved assertion.
"""
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw
from fbshare import anchors, browser, driver as D, guards, imagelogic, winmouse
from tests.test_copy19 import NAME_A, NAME_B, NAME_C, STATIC, Harness, group, row_box, screen_image


def glyph_screen(backdrop=10, glyph=True, visible=(NAME_A,), size=(400, 300)):
    """A screen whose share_button box holds a bright glyph on a plain backdrop, so the backdrop can be moved while
    the glyph stays exactly where it was. The backdrop is what a playing reel changes."""
    im = screen_image(visible, size)
    d = ImageDraw.Draw(im)
    d.rectangle(STATIC, fill=(backdrop, backdrop, backdrop))
    if glyph:
        d.rectangle((262, 62, 308, 88), fill=(255, 255, 255))
    return im


class Glyph:
    """A driver whose share_button anchor was recorded on `cal_image` and which then serves `serve`."""

    def __init__(self, cal_image, serve, **kw):
        self.h = Harness(**kw)
        anchors.record(self.h.cal, "share_button", STATIC, cal_image)
        anchors.save(os.path.join(self.h.root, "calibration.json"), self.h.cal)
        self.h.images = [serve]
        self.dr = self.h.dr

    def events(self, step):
        return [e for e in self.dr.events if e["step"] == step]


# ---------------------------------------------------------------- 3: the share button over playing video
class TTheShareButtonGlyphRule(unittest.TestCase):
    def test_the_exact_match_still_wins_and_clicks_once(self):
        im = glyph_screen()
        g = Glyph(im, im)
        g.dr._click_item("share_button", group(), "share_button")
        self.assertEqual(g.h.clicks, [STATIC], "the exact match did not click the calibrated box")
        self.assertEqual([e["how"] for e in g.events("anchor_glyph")], ["exact"])
        self.assertEqual(g.events("anchor_retry"), [], "a control that matched exactly was retried")

    def test_a_moved_backdrop_still_clicks_when_the_glyph_is_there(self):
        g = Glyph(glyph_screen(backdrop=10), glyph_screen(backdrop=90))
        g.dr._click_item("share_button", group(), "share_button")
        self.assertEqual(g.h.clicks, [STATIC])
        hows = [e["how"] for e in g.events("anchor_glyph")]
        self.assertEqual(hows, ["glyph"], "the glyph rule did not stand in for the exact signature")
        self.assertGreater(g.events("anchor_glyph")[0]["diff"], 6,
                           "the test screen is too close to the calibration: the exact check never refused")

    def test_a_box_with_no_glyph_refuses_and_names_the_numbers(self):
        g = Glyph(glyph_screen(backdrop=10), glyph_screen(backdrop=10, glyph=False))
        with self.assertRaises(guards.Refuse) as c:
            g.dr._click_item("share_button", group(), "share_button")
        self.assertEqual(c.exception.why, "anchor_mismatch")
        self.assertEqual(g.h.clicks, [], "a control with no glyph in its box was clicked")
        self.assertEqual([e["attempt"] for e in g.events("anchor_retry")], [1, 2, 3], "the retry did not get three looks")
        self.assertEqual(len(g.events("anchor_score")), 3, "every look must carry its numbers")
        self.assertTrue(g.events("anchor_refused")[0]["shot"], "the refusing screen was not kept")

    def test_a_fully_bright_box_does_not_pass(self):
        g = Glyph(glyph_screen(backdrop=10), glyph_screen(backdrop=255, glyph=True))
        with self.assertRaises(guards.Refuse) as c:
            g.dr._click_item("share_button", group(), "share_button")
        self.assertEqual(c.exception.why, "anchor_mismatch")
        self.assertEqual(g.h.clicks, [])

    def test_a_control_that_is_not_the_share_button_never_uses_the_glyph_rule(self):
        g = Glyph(glyph_screen(backdrop=10), glyph_screen(backdrop=90))
        with self.assertRaises(guards.Refuse) as c:
            g.dr._click_item("search_field", group(), "share_dialog")
        self.assertEqual(c.exception.why, "anchor_mismatch")
        self.assertEqual(g.h.clicks, [], "a moved backdrop let a control that is not over video pass")

    def test_the_video_control_list_is_exactly_the_share_button(self):
        self.assertEqual(D.VIDEO_CONTROLS, ("share_button",))

    def test_glyph_ok_needs_enough_bright_cells_to_say_anything(self):
        stored = bytes([1] * 4 + [0] * 252)
        ok, kept, sc, nc = imagelogic.glyph_ok(stored, stored)
        self.assertFalse(ok, "a mask with four bright cells was treated as a shape")
        self.assertEqual((kept, sc, nc), (4, 4, 4))

    def test_glyph_ok_rejects_a_region_that_went_dark_or_solid(self):
        stored = bytes([1] * 40 + [0] * 216)
        dark = bytes(256)
        solid = bytes([1] * 256)
        self.assertFalse(imagelogic.glyph_ok(stored, dark)[0], "a dark region passed as a glyph")
        self.assertFalse(imagelogic.glyph_ok(stored, solid)[0], "one bright field passed as a glyph")


class TWhatCompensatesIt(unittest.TestCase):
    """The one assertion that moved, and what still has to hold around it."""

    def test_a_blank_region_is_still_never_clicked(self):
        g = Glyph(glyph_screen(backdrop=10), glyph_screen(backdrop=10, glyph=False))
        with self.assertRaises(guards.Refuse):
            g.dr._click_item("share_button", group(), "share_button")
        self.assertEqual(g.h.clicks, [])

    def test_the_dialog_after_it_still_needs_its_exact_anchor(self):
        """A click that lands on the wrong control refuses at the next control, before anything is typed."""
        g = Glyph(glyph_screen(backdrop=10), glyph_screen(backdrop=90))
        g.dr._click_item("share_button", group(), "share_button")
        with self.assertRaises(guards.Refuse) as c:
            g.dr._click_item("search_field", group(), "share_dialog")
        self.assertEqual(c.exception.why, "anchor_mismatch")
        self.assertEqual(g.h.clicks, [STATIC], "the second control was clicked without its own anchor matching")


# ---------------------------------------------------------------- 2: the search is proven
class TTheSearchIsProven(unittest.TestCase):
    def test_the_typed_name_is_logged_and_the_type_line_stays_single(self):
        h = Harness(visible=(NAME_A,))
        h.dr._step_select_group(group())
        typed = h.rows("search_typed")
        self.assertEqual(len(typed), 1)
        self.assertEqual(typed[0]["want"], NAME_A)
        self.assertEqual(typed[0]["chars"], len(NAME_A))
        self.assertEqual(len(h.rows("type")), 1, "the copy 10 line moved or multiplied")

    def test_a_changed_list_is_logged_true(self):
        h = Harness(visible=(NAME_A,), images=[screen_image((NAME_A,)), screen_image((NAME_B,))])
        with self.assertRaises(guards.Refuse):
            h.dr._step_select_group(group())
        rows = h.rows("search_rows")
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["changed"], "a list that changed was logged as unchanged")

    def test_an_unchanged_list_is_logged_false_and_the_reason_is_unchanged(self):
        h = Harness(visible=(NAME_A, NAME_B, NAME_C), second=True)
        with self.assertRaises(guards.Refuse) as c:
            h.dr._step_select_group(group(name="اسم مش موجود"))
        self.assertEqual(c.exception.why, "target_not_in_list", "copy 13/19's reason moved")
        self.assertFalse(h.rows("search_rows")[0]["changed"], "a static list was logged as changed")
        self.assertEqual(h.clicks, [], "a row was clicked although none of them matched")

    def test_the_row_that_matches_is_still_the_row_that_is_clicked(self):
        h = Harness(visible=(NAME_A,))
        self.assertEqual(h.dr._step_select_group(group()), {})
        self.assertEqual(h.clicks, [row_box(0)])

    def test_the_field_is_cleared_before_typing_when_the_mouse_can_send_keys(self):
        h = Harness(visible=(NAME_A,))
        keys = []
        h.dr.mouse.key = lambda name: keys.append(name)
        h.dr._step_select_group(group())
        self.assertEqual(keys, ["ctrl+a"], "the field was appended to instead of replaced")


# ---------------------------------------------------------------- 1: the address bar is proven
class G:
    def __init__(self):
        self.calls = []

    def hotkey(self, *k):
        self.calls.append(("hotkey",) + k)

    def write(self, t, interval=0):
        self.calls.append(("write", t))

    def press(self, k):
        self.calls.append(("press", k))


class M:
    def __init__(self, ok=True, cls="Chrome_OmniboxView"):
        self.ok, self.cls = ok, cls

    def address_bar_focused(self):
        return self.ok, self.cls


URL = "https://www.facebook.com/reel/1234567890123"


def open_with(mouse=None):
    b = browser.Browser(mouse=mouse, sleep=lambda s: None)
    g = G()
    b._pyautogui = lambda: g
    b.focus = lambda: g.calls.append(("focus",))
    return b, g


class TTheAddressBarIsProven(unittest.TestCase):
    def test_a_dialog_is_closed_and_a_fresh_tab_opened_before_the_url(self):
        b, g = open_with(M())
        b.open_url(URL)
        presses = [c for c in g.calls if c[0] == "press"]
        self.assertEqual(presses[:2], [("press", "esc"), ("press", "esc")], "an open dialog was not closed first")
        self.assertLess(g.calls.index(("hotkey", "ctrl", "t")), g.calls.index(("hotkey", "ctrl", "l")),
                        "the fresh tab did not come before the address bar keystroke")

    def test_the_page_having_the_focus_refuses_and_types_nothing(self):
        b, g = open_with(M(ok=False, cls="Chrome_RenderWidgetHostHWND"))
        with self.assertRaises(browser.EnvError) as c:
            b.open_url(URL)
        self.assertTrue(c.exception.why.startswith("address_bar_not_focused:"), c.exception.why)
        self.assertFalse([x for x in g.calls if x[0] == "write"], "the URL was typed with the page holding the focus")
        self.assertNotIn(("press", "enter"), g.calls)

    def test_the_focus_check_is_logged_with_the_window_class(self):
        logged = []
        b = browser.Browser(mouse=M(ok=True, cls="Chrome_OmniboxView"), sleep=lambda s: None,
                            log=lambda step, note="", **kw: logged.append((step, note, kw)))
        b._pyautogui = lambda: G()
        b.focus = lambda: None
        b.open_url(URL)
        self.assertEqual([x[0] for x in logged], ["focus_check", "navigate"])
        self.assertEqual(logged[0][2]["cls"], "Chrome_OmniboxView")

    def test_a_mouse_that_cannot_report_the_focus_still_types(self):
        b, g = open_with(None)
        b.open_url(URL)
        self.assertTrue([x for x in g.calls if x[0] == "write" and x[1] == URL])
        self.assertIn(("press", "enter"), g.calls)

    def test_a_group_page_is_still_refused(self):
        b, g = open_with(M())
        with self.assertRaises(browser.EnvError) as c:
            b.open_url("https://www.facebook.com/groups/1000000")
        self.assertEqual(c.exception.why, "group_url_not_opened")

    def test_the_focus_reader_says_page_for_the_render_window_and_bar_for_the_omnibox(self):
        class U:
            def __init__(self, cls):
                self.cls = cls

            def GetForegroundWindow(self):
                return 1

            def GetWindowThreadProcessId(self, hwnd, ptr):
                return 7

            def GetGUIThreadInfo(self, tid, ptr):
                ptr._obj.hwndFocus = 99
                return 1

            def GetClassNameW(self, hwnd, buf, n):
                buf.value = self.cls
                return len(self.cls)
        ok, cls = winmouse.address_bar_focused(U("Chrome_OmniboxView"))
        self.assertTrue(ok)
        ok, cls = winmouse.address_bar_focused(U("Chrome_RenderWidgetHostHWND"))
        self.assertFalse(ok)
        self.assertEqual(cls, "Chrome_RenderWidgetHostHWND")

    def test_an_unknown_class_is_not_evidence_that_the_page_has_the_focus(self):
        class U:
            def GetForegroundWindow(self):
                return 1

            def GetWindowThreadProcessId(self, hwnd, ptr):
                return 7

            def GetGUIThreadInfo(self, tid, ptr):
                ptr._obj.hwndFocus = 99
                return 1

            def GetClassNameW(self, hwnd, buf, n):
                buf.value = "SomethingElse"
                return 12
        self.assertTrue(winmouse.address_bar_focused(U())[0])


class TThePasteIsTypedTwice(unittest.TestCase):
    def test_paste_selects_pastes_twice_and_puts_the_owner_clipboard_back(self):
        import fbshare.winmouse as W
        calls = []
        saved = {}

        old_clip, old_set = W.get_clipboard, W.set_clipboard
        W.get_clipboard = lambda api=None: "owner text"
        W.set_clipboard = lambda text, api=None: saved.setdefault("set", []).append(text) or True
        try:
            real = sys.modules.get("pyautogui")

            class Mod:
                @staticmethod
                def hotkey(*k):
                    calls.append(("hotkey",) + k)
            sys.modules["pyautogui"] = Mod
            try:
                n = W.paste_text(NAME_A, sleep=lambda s: None)
            finally:
                if real is None:
                    sys.modules.pop("pyautogui", None)
                else:
                    sys.modules["pyautogui"] = real
        finally:
            W.get_clipboard, W.set_clipboard = old_clip, old_set
        self.assertEqual(n, len(NAME_A))
        self.assertEqual([c for c in calls if c == ("hotkey", "ctrl", "v")].__len__(), 2, "the paste was not tried twice")
        self.assertEqual(saved["set"][0], NAME_A, "the group name never reached the clipboard")
        self.assertEqual(saved["set"][-1], "owner text", "the owner's clipboard was not put back")


class TTheBuildIsReview24(unittest.TestCase):
    def test_the_build_marker_is_the_exact_copy_string(self):
        import fbshare
        self.assertEqual(fbshare.MARKER, "review-24")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "tests", "test_copy24.py")))

    def test_version_prints_the_marker(self):
        import contextlib
        from fbshare import main as M
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            M.cmd_version(None)
        self.assertIn("build: review-24", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
