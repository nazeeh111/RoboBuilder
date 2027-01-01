"""The offline workshop uses only released files and refuses pre-existing or unsafe destinations."""

import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from checks.offline import Contents, bundle, members


def packed(*entries):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for name, mode in entries:
            i = ZipInfo(name)
            i.external_attr = mode << 16
            z.writestr(i, b"example")
    return buf.getvalue()


class Portable(unittest.TestCase):
    def test_rejects_traversal_links_case_aliases(self):
        regular = 0o100644
        item = ("kit/Guide.md", regular)
        self.assertEqual(dict(members(packed(item))), {item[0]: b"example"})
        for other in (
            ("../Guide.md", regular),
            ("kit/./Guide.md", regular),
            ("link", 0o120777),
            ("kit/guide.md", regular),
            ("/abs", regular),
            ("bad\\path", regular),
        ):
            with self.subTest(name=other[0]), self.assertRaises(ValueError):
                list(members(packed(item, other)))

    def test_broken_link(self):
        links = Contents({"A/viewer.html": b""})
        links.feed('<a href="A/viewer.html">Viewer</a>')
        self.assertEqual(links.links, ["A/viewer.html"])
        with self.assertRaises(ValueError):
            links.feed('<img src="missing.png">')

    def test_does_not_merge_workspaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "Offline"
            existing = root / "older.zip"
            existing.write_bytes(b"earlier work")
            for args in ((folder, existing), (root, None), (folder, folder / "nested.zip")):
                with self.assertRaises(ValueError):
                    bundle(*args)
            self.assertFalse(folder.exists())
            self.assertEqual(existing.read_bytes(), b"earlier work")


if __name__ == "__main__":
    unittest.main()
