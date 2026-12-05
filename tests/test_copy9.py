"""Copy 9: `py -m fbshare.main import-342`, the one command that brings the 3.4.2 group lists into 4.0.0."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fbshare import import342, main as M, store as SM

HEADER = "group_id,page_id,name,post_count\n"
ARABIC = "\u0634\u0646\u0637\u0629 \u062a\u062c\u0631\u064a\u0628\u064a\u0629 \u0648\u0627\u062d\u062f\u0629"


def write_csv(root, body, name="accepted_groups.csv"):
    p = os.path.join(root, name)
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        f.write(HEADER + body)
    return p


class TConvert(unittest.TestCase):
    def test_rows_are_grouped_by_page_with_a_url_built_from_the_id(self):
        rows = import342.read_rows(write_csv(tempfile.mkdtemp(),
                                            "1000001,mybag,%s,0\n1000002,mybag,Second Group,3\n2000001,khatwa,Step,1\n" % ARABIC))
        conv = import342.convert(rows)
        self.assertEqual(conv["errors"], [])
        self.assertEqual(sorted(conv["pages"]), ["khatwa", "mybag"])
        self.assertEqual([r["group_id"] for r in conv["pages"]["mybag"]], ["1000001", "1000002"])
        self.assertEqual(conv["pages"]["mybag"][0]["name"], ARABIC)
        self.assertEqual(conv["pages"]["mybag"][0]["url"], "https://www.facebook.com/groups/1000001")
        self.assertEqual(conv["pages"]["khatwa"][0]["url"], "https://www.facebook.com/groups/2000001")

    def test_a_bad_row_is_named_and_kept_out(self):
        rows = import342.read_rows(write_csv(tempfile.mkdtemp(), "1000001,mybag,ok,0\nnot-a-number,mybag,bad,0\n"))
        conv = import342.convert(rows)
        self.assertEqual(conv["errors"], [(2, "bad_or_missing_id")])
        self.assertEqual([r["group_id"] for r in conv["pages"]["mybag"]], ["1000001"])

    def test_duplicate_empty_name_and_missing_page_are_each_named(self):
        rows = import342.read_rows(write_csv(tempfile.mkdtemp(),
                                            "1000001,mybag,one,0\n1000001,mybag,two,0\n1000002,mybag,,0\n1000003,,three,0\n"))
        conv = import342.convert(rows)
        self.assertEqual(conv["errors"], [(2, "duplicate_id"), (3, "empty_name"), (4, "bad_page")])


class TImport342(unittest.TestCase):
    def test_it_imports_every_page_in_one_run(self):
        root = tempfile.mkdtemp()
        src = write_csv(root, "1000001,mybag,%s,0\n1000002,mybag,Second,3\n2000001,khatwa,Step,1\n" % ARABIC)
        res = import342.import_342(src, root)
        self.assertEqual(res["pages"], [("khatwa", 1), ("mybag", 2)])
        self.assertEqual(res["total"], 3)
        self.assertEqual(res["rows"], 3)
        st = SM.Store(os.path.join(root, "fbshare.sqlite"))
        got = {r["group_id"]: dict(r) for r in st.db.execute("SELECT group_id,page,name,url FROM groups")}
        self.assertEqual(got["1000001"]["name"], ARABIC)
        self.assertEqual(got["1000001"]["page"], "mybag")
        self.assertEqual(got["2000001"]["url"], "https://www.facebook.com/groups/2000001")

    def test_a_second_run_updates_instead_of_duplicating(self):
        root = tempfile.mkdtemp()
        src = write_csv(root, "1000001,mybag,one,0\n")
        import342.import_342(src, root)
        import342.import_342(src, root)
        st = SM.Store(os.path.join(root, "fbshare.sqlite"))
        self.assertEqual(st.db.execute("SELECT COUNT(*) c FROM groups").fetchone()["c"], 1)

    def test_one_bad_row_imports_nothing(self):
        root = tempfile.mkdtemp()
        src = write_csv(root, "1000001,mybag,good,0\n1000002,mybag,,0\n")
        with self.assertRaises(import342.Import342Error) as c:
            import342.import_342(src, root)
        self.assertEqual(c.exception.why, "bad_rows_in_source")
        self.assertEqual(c.exception.bad, [(2, "empty_name")])
        self.assertFalse(os.path.exists(os.path.join(root, "fbshare.sqlite")), "the store was touched")

    def test_missing_source_and_empty_file_are_named(self):
        root = tempfile.mkdtemp()
        with self.assertRaises(import342.Import342Error) as c:
            import342.import_342(os.path.join(root, "nope.csv"), root)
        self.assertEqual(c.exception.why, "source_not_found")
        with self.assertRaises(import342.Import342Error) as c:
            import342.import_342(write_csv(root, ""), root)
        self.assertEqual(c.exception.why, "no_rows")

    def test_a_group_that_belongs_to_another_page_is_refused(self):
        root = tempfile.mkdtemp()
        st = SM.Store(os.path.join(root, "fbshare.sqlite"))
        st.import_rows("mybag", [{"group_id": "1000001", "name": "one",
                                  "url": "https://www.facebook.com/groups/1000001"}], ("mybag",))
        src = write_csv(root, "1000001,khatwa,one,0\n")
        with self.assertRaises(import342.Import342Error) as c:
            import342.import_342(src, root)
        self.assertEqual(c.exception.why, "id_belongs_to_other_page")

    def test_the_default_source_is_the_3_4_2_program_folder(self):
        p = import342.default_source().replace("\\", "/")
        self.assertTrue(p.endswith("/fbshare/accepted_groups.csv"), p)


class TImport342Cli(unittest.TestCase):
    def run_cli(self, argv, root):
        old = M.ROOT
        M.ROOT = root
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                code = M.main(argv)
        finally:
            M.ROOT = old
        return code, buf.getvalue()

    def test_the_command_prints_one_line_per_page_and_a_total(self):
        root = tempfile.mkdtemp()
        src = write_csv(root, "1000001,mybag,one,0\n1000002,mybag,two,3\n2000001,khatwa,three,1\n")
        code, out = self.run_cli(["import-342", "--from", src], root)
        self.assertEqual(code, 0, out)
        self.assertIn("import-342: read 3 rows from accepted_groups.csv", out)
        self.assertIn("page khatwa: 1 groups", out)
        self.assertIn("page mybag: 2 groups", out)
        self.assertIn("total: 3 groups imported for 2 pages", out)

    def test_the_command_refuses_a_bad_row_and_imports_nothing(self):
        root = tempfile.mkdtemp()
        src = write_csv(root, "1000001,mybag,one,0\nbad,mybag,two,0\n")
        code, out = self.run_cli(["import-342", "--from", src], root)
        self.assertEqual(code, 2)
        self.assertIn("REFUSED: bad_rows_in_source", out)
        self.assertIn("row 2: bad_or_missing_id", out)
        self.assertIn("nothing imported (all or nothing)", out)
        self.assertFalse(os.path.exists(os.path.join(root, "fbshare.sqlite")))

    def test_the_missing_source_message_says_where_it_looked(self):
        root = tempfile.mkdtemp()
        code, out = self.run_cli(["import-342", "--from", os.path.join(root, "nope.csv")], root)
        self.assertEqual(code, 2)
        self.assertIn("REFUSED: source_not_found", out)
        self.assertIn("looked for:", out)
        self.assertIn("--from", out)


if __name__ == "__main__":
    unittest.main()
