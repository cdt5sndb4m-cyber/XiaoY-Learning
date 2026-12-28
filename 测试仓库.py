"""Synthetic regression checks for the manual repository preflight."""
from hashlib import sha256
import subprocess
import unittest

import 检查仓库 as check


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.base = {check.ASSET_LIST: b"", ".gitignore": b"", "preview/.gitignore": b""}

    def test_ignore_rules(self):
        private = [
            "数据/xiaoy.sqlite3", "preview/数据/笔记.md", "恢复副本/记录.md", "备份/清单.md",
            "preview/内容/私人讲义.md", "preview/截图.png", "preview/课件.pdf", "个人.docx",
            "preview/.env.local", "deps/private.key", "preview/依赖/包.py", "draft.db-wal",
            "preview/另一份.json", "改名.txt", "preview/改名.html", "preview/.ui-test/a.js",
        ]
        public = check.git("ls-files", "-z").decode("utf8").strip("\0").split("\0")
        data = ("\0".join(private + public) + "\0").encode("utf8")
        cmd = ["git", "check-ignore", "--no-index", "-z", "--stdin"]
        out = subprocess.run(cmd, cwd=check.ROOT, input=data, stdout=subprocess.PIPE, check=True).stdout
        self.assertEqual(set(out.decode("utf8").strip("\0").split("\0")), set(private))

    def test_force_added_data(self):
        for name in ("数据/个人.md", "preview/内容/课堂.md", "学习记录-临时.json", "资料.txt",
                     "preview/副本.html", "preview/另一份.json", "docs/images/临时.png"):
            with self.subTest(name=name):
                self.assertTrue(check.inspect({**self.base, name: b"{}"}))

    def test_sensitive_markers_are_not_echoed(self):
        for value in (b"ghp_" + b"x" * 32, b"-----BEGIN " + b"PRIVATE KEY-----",
                      b'password=' + b'"synthetic-only"', b"simulated@" + b"example.invalid",
                      b"13" + b"0" * 9, b"C:/" + b"Users/fixture/example"):
            with self.subTest(kind=value[:3]):
                errors = check.inspect({**self.base, "demo.md": value})
                self.assertTrue(errors)
                self.assertNotIn(value.decode(), "\n".join(errors))

    def test_checked_assets_and_links(self):
        name, data = "docs/images/demo.png", b"fixture"
        files = {**self.base, name: data,
                 check.ASSET_LIST: (sha256(data).hexdigest() + "  " + name + "\n").encode(),
                 "preview/README.md": b"![sample](../docs/images/demo.png)"}
        self.assertEqual(check.inspect(files), [])
        self.assertTrue(check.inspect({**files, name: b"replacement"}))
        self.assertTrue(check.inspect({**files, "README.md": b"[missing](missing.md)"}))

    def test_invalid_text(self):
        for name, data in [("demo.py", b"if ("), ("demo.md", b"\xff"), ("demo.md", b"\x00")]:
            self.assertTrue(check.inspect({**self.base, name: data}))
        self.base[".gitignore"] = b"!/demo.json\n"
        self.assertTrue(check.inspect({**self.base, "demo.json": b"{"}))
        self.assertEqual(check.inspect({**self.base, "demo.json": b"{}"}), [])


if __name__ == "__main__":
    unittest.main()
