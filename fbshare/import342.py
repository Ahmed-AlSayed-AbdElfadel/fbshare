"""One command to bring the 3.4.2 group lists into 4.0.0 (copy 9).

3.4.2 exports `accepted_groups.csv` into its own program folder with the columns
    group_id, page_id, name, post_count
(`python -m fbshare.main lists` in the 3.4.2 folder writes accepted, rejected and pending lists there).

4.0.0 needs, for every page, a row of group_id, page_id, name and the group URL, imported page by page. Doing that
by hand, per page, with a URL column, is where a non-developer breaks the file. This module does the whole
conversion in one pass: it groups the rows by page_id, builds the URL from the group_id, and imports every page.

Nothing is imported when a single row is bad: the conversion runs first, the store is touched only after every row
of the file has passed. Every refusal carries a fixed reason, so the message can be searched for.
"""
import csv
import os
import re

ID_RE = re.compile(r"^\d{5,25}$")
URL_RE = re.compile(r"^https://(www\.|m\.|web\.)?facebook\.com/groups/[^\s<>]+$", re.I)
URL_BASE = "https://www.facebook.com/groups/"
ID_KEYS = ("group_id", "id", "gid")
PAGE_KEYS = ("page_id", "page")
NAME_KEYS = ("name", "group_name", "group")


class Import342Error(Exception):
    """A refusal with a fixed reason and, when rows are bad, the list of (row number, why)."""

    def __init__(self, why, bad=None):
        super().__init__(why)
        self.why = why
        self.bad = bad or []


def default_source():
    """The 3.4.2 program folder's export: %USERPROFILE%\\fbshare\\accepted_groups.csv."""
    return os.path.join(os.path.expanduser("~"), "fbshare", "accepted_groups.csv")


def _pick(row, keys):
    for k in keys:
        if k in row and row[k] is not None:
            return str(row[k]).strip()
    for k, v in row.items():                                  # tolerate a BOM or a space in the header
        if k and k.strip().lower() in keys and v is not None:
            return str(v).strip()
    return ""


def read_rows(path):
    """The CSV rows as dicts. utf-8-sig because 3.4.2 writes a BOM."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def convert(rows):
    """{page: [{"group_id","page_id","name","url"}, ...]} plus the rows that are bad.
    Returns {"pages": {...}, "errors": [(row number, why)], "rows": n}."""
    pages, errors, seen = {}, [], set()
    for i, row in enumerate(rows, 1):
        gid = _pick(row, ID_KEYS)
        page = _pick(row, PAGE_KEYS)
        name = _pick(row, NAME_KEYS)
        url = URL_BASE + gid if gid else ""
        why = None
        if not page:
            why = "bad_page"
        elif not ID_RE.match(gid):
            why = "bad_or_missing_id"
        elif gid in seen:
            why = "duplicate_id"
        elif not name:
            why = "empty_name"
        elif not URL_RE.match(url):
            why = "bad_url"
        if why:
            errors.append((i, why))
            continue
        seen.add(gid)
        pages.setdefault(page, []).append({"group_id": gid, "page_id": page, "name": name, "url": url})
    return {"pages": pages, "errors": errors, "rows": len(rows)}


def import_342(source=None, root=".", store_factory=None):
    """Reads the 3.4.2 accepted list and imports it page by page into the 4.0.0 store.
    Returns {"source", "pages": [(page, count)], "total", "rows"}. Raises Import342Error with a fixed reason."""
    from . import store as storemod

    src = source or default_source()
    if not os.path.exists(src):
        raise Import342Error("source_not_found")
    try:
        rows = read_rows(src)
    except (OSError, csv.Error, UnicodeDecodeError):
        raise Import342Error("source_unreadable")
    if not rows:
        raise Import342Error("no_rows")
    conv = convert(rows)
    if conv["errors"]:
        raise Import342Error("bad_rows_in_source", conv["errors"])
    st = (store_factory or (lambda: storemod.Store(os.path.join(root, "fbshare.sqlite"))))()
    pages = sorted(conv["pages"])
    conflicts = []
    for page in pages:                                        # a group that already belongs to another page
        for r in conv["pages"][page]:
            cur = st.db.execute("SELECT page FROM groups WHERE group_id=?", (r["group_id"],)).fetchone()
            if cur and cur["page"] != page:
                conflicts.append((r["group_id"], "id_belongs_to_other_page"))
    if conflicts:
        raise Import342Error("id_belongs_to_other_page", conflicts)
    out = []
    for page in pages:
        res = st.import_rows(page, conv["pages"][page], tuple(pages))
        if res["errors"]:
            raise Import342Error("store_refused", [(r, why) for r, why in res["errors"]])
        out.append((page, res["imported"]))
    return {"source": os.path.basename(src), "pages": out, "total": sum(n for _p, n in out), "rows": conv["rows"]}
