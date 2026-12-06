"""The post each page shares (req 91). config.json carries `post_urls`: one post URL per page, the same shape 3.4.2
had. The flow opens THAT post and works from it; a group URL is never navigated to, only the share dialog's own group
search reaches a group.

Two shapes are accepted, and nothing else:
    a reel:        https://www.facebook.com/reel/<reel id>
    a normal post: https://www.facebook.com/<page>/posts/<post id>        (also /posts/pfbid...)
A `share/r/<code>` link is NOT accepted: it is the share copy of a post, not the post's own URL, and the same post
opens at a different address each time it is shared. Open the share link in Chrome once and copy the address it lands
on; that is the value config.json needs.

Every refusal here is a fixed reason, so a line in the log can be searched for:
    post_url_missing            the page has no post URL in config.json
    post_url_not_https          not an https URL
    post_url_not_facebook       the host is not facebook.com or a real subdomain of it (a userinfo part also lands here)
    post_url_bad_port           a port other than 443
    post_url_is_a_group         it points at /groups/..., which is a group page, not a post
    post_url_not_a_post         the path is not one of the two post shapes above (a share/r link, /videos/, a profile)
    post_url_bad_chars          whitespace, a tab, a newline, a backslash or <> in the URL
    post_url_unparseable        the URL parser rejected it
A page-suffixed reason (`post_url_missing:mybag`) names the page the URL is missing for.
"""
import re
from urllib.parse import urlsplit

HOSTS = ("facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com")
GROUP_PATH = re.compile(r"^/groups(/|$)", re.I)
REEL_RE = re.compile(r"^/reel/\d{5,}/?$")
POST_RE = re.compile(r"^/[A-Za-z0-9._%-]+/posts/(?:pfbid)?[0-9A-Za-z]{5,}/?$")


class PostUrlError(Exception):
    """A refusal with a fixed reason and, when the page matters, the page in it."""

    def __init__(self, why):
        super().__init__(why)
        self.why = why


def is_group_url(url):
    """True for a group page URL. The run never navigates to one: the only route to a group is the share dialog."""
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return False
    return bool(GROUP_PATH.match(parts.path or ""))


def check(url):
    """(ok, why) for one post URL. Does not look at config.json and does not touch a screen."""
    u = (url or "").strip() if isinstance(url, str) else ""
    if not u:
        return False, "post_url_missing"
    if any(c in u for c in ("\\", " ", "\t", "\r", "\n", "<", ">")):      # < and > only appear in the example placeholder
        return False, "post_url_bad_chars"
    try:
        parts = urlsplit(u)
    except ValueError:
        return False, "post_url_unparseable"
    if (parts.scheme or "").lower() != "https":
        return False, "post_url_not_https"
    if "@" in (parts.netloc or ""):                       # user:pass@host is never a Facebook post link
        return False, "post_url_not_facebook"
    host = (parts.hostname or "").lower()                  # hostname, not a split on ":": handles a port and IPv6
    if host not in HOSTS:
        return False, "post_url_not_facebook"
    try:
        port = parts.port
    except ValueError:
        return False, "post_url_bad_port"
    if port not in (None, 443):
        return False, "post_url_bad_port"
    path = parts.path or ""
    if GROUP_PATH.match(path):
        return False, "post_url_is_a_group"
    if not (REEL_RE.match(path) or POST_RE.match(path)):
        return False, "post_url_not_a_post"                # a share/r link, /videos/, a profile, a bare host
    return True, ""


def post_urls(cfg):
    """The `post_urls` block of config.json, or {} when it is absent or not a dict."""
    block = (cfg or {}).get("post_urls") if isinstance(cfg, dict) else None
    return block if isinstance(block, dict) else {}


def for_page(cfg, page):
    """The post URL of one page. Raises PostUrlError with a page-suffixed reason when it is missing or unusable."""
    page = (page or "").strip() if isinstance(page, str) else ""
    raw = post_urls(cfg).get(page) if page else None
    ok, why = check(raw)
    if not ok:
        raise PostUrlError(why + (":" + page if page else ""))
    return (raw or "").strip()


def check_pages(cfg, pages):
    """Every page in this session, checked before any window is touched.
    Returns ({"page": url}, []) when all are fine, or ({}, [(page, why), ...]) naming every page that is not."""
    good, bad = {}, []
    for page in sorted({(p or "").strip() for p in pages if isinstance(p, str) and (p or "").strip()}):
        try:
            good[page] = for_page(cfg, page)
        except PostUrlError as e:
            bad.append((page, e.why.split(":")[0]))       # the page is already the key here, so no page suffix
    return good, bad
