import unittest

from harness.control_plane.nodes.diff_parse import parse_diff

from tests.app.harness.control_plane.nodes.helpers import added


class DiffParseTests(unittest.TestCase):
    def test_collects_added_and_removed_lines_per_file(self):
        diff = "--- a/a.py\n+++ b/a.py\n@@ -1,2 +1,2 @@\n keep\n-old\n+new\n"
        (f,) = parse_diff(diff)
        self.assertEqual((f.path, f.added, f.removed), ("a.py", ["new"], ["old"]))

    def test_added_line_that_looks_like_a_header_does_not_switch_files(self):
        diff = added("a.py", "x = 1", "++ b/docs/x.md", "y = 2")
        (f,) = parse_diff(diff)
        self.assertEqual(f.path, "a.py")
        self.assertEqual(f.added, ["x = 1", "++ b/docs/x.md", "y = 2"])

    def test_deleted_file_has_no_added_lines(self):
        self.assertEqual(parse_diff("--- a/x.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-gone\n"), [])
