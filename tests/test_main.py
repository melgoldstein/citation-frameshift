"""The command line: a clear line and an exit code for everything that can go wrong, never a traceback."""
import contextlib
import http.client
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from frameshift.__main__ import main
from tests.helpers import lose, made_up
from tests.test_read import Jats, as_markdown, mark, xml


class Main(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def file(self, name, content):
        path = self.folder / name
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return str(path)

    def run_main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = main([str(a) for a in args])
        return code, out.getvalue()

    def test_exit_code_tells_the_verdict(self):
        code, out = self.run_main("check", self.file("bad.md", as_markdown(lose(made_up(), 20))))
        self.assertEqual(code, 1)
        self.assertIn("[21] to the end: 1 place too high.", out)
        code, out = self.run_main("check", self.file("good.md", "\ufeff" + as_markdown(made_up())))      # with a byte order mark
        self.assertEqual((code, "No shift found" in out, out.startswith("Made up")), (0, True, True))

    def test_what_cannot_be_read(self):
        for name, content in (("broken.xml", "<article>"), ("latin.md", "caf\xe9 [1]".encode("latin-1")), ("strange.xml", '<?xml version="1.0" encoding="foo-9"?><a/>'),
                              ("deep.xml", b"<article><body>" + b"<p>" * 3000 + b"</p>" * 3000 + b"</body></article>")):
            code, out = self.run_main("check", self.file(name, content))
            self.assertEqual((code, out.count("\n")), (2, 1), name)
            self.assertIn("Cannot read", out)
        self.assertEqual(self.run_main("check", self.folder / "missing.md")[0], 2)
        self.assertEqual(self.run_main("check", self.folder)[0], 2)

    def test_what_cannot_be_checked(self):
        text = " ".join(f"Someone wrote this {mark(1900 + i, i)}." for i in range(1, 41))
        code, out = self.run_main("check", self.file("years.xml", xml(text)))
        self.assertEqual(code, 2)
        self.assertIn("Cannot check this paper", out)

    def test_repair(self):
        bad = self.file("bad.md", as_markdown(lose(made_up(), 20)))
        code, out = self.run_main("check", bad, "--repair", self.folder / "new" / "fixed.md")
        self.assertEqual(code, 1)
        self.assertEqual(self.run_main("check", self.folder / "new" / "fixed.md")[0], 0)
        code, out = self.run_main("check", self.file("x.xml", xml(Jats.many)), "--repair", self.folder / "x.md")
        self.assertEqual((code, (self.folder / "x.md").exists()), (2, False))
        self.assertIn("needs a .md or .txt file", out)

    def test_no_file_is_written_over_the_paper(self):
        text = as_markdown(lose(made_up(), 20))
        bad = self.file("bad.md", text)
        for more in (["--repair", bad], ["--page", bad], ["--repair", self.folder / "x" / ".." / "bad.md"], ["--page", self.folder / "a", "--repair", self.folder / "a"]):
            code, out = self.run_main("check", bad, *more)
            self.assertEqual((code, Path(bad).read_text(encoding="utf-8"), (self.folder / "a").exists()), (2, text, False))
            self.assertIn("different file names", out)

    def test_repair_keeps_the_ends_of_the_lines(self):
        bad = self.file("bad.md", as_markdown(lose(made_up(), 20)).replace("\n", "\r\n"))
        self.run_main("check", bad, "--repair", self.folder / "fixed.md")
        fixed = (self.folder / "fixed.md").read_bytes()
        self.assertEqual((fixed.count(b"\n"), b"\r\r" in fixed), (fixed.count(b"\r\n"), False))

    def test_raised_numbers_are_not_repaired(self):
        text = re.sub(r"\[(\d+)\]", r"<sup>\1</sup>", as_markdown(lose(made_up(), 20))).replace("## Ref", "About 10<sup>21</sup> atoms.\n\n## Ref")
        code, out = self.run_main("check", self.file("raised.md", text), "--repair", self.folder / "fixed.md")
        self.assertEqual((code, (self.folder / "fixed.md").exists()), (2, False))
        self.assertIn("can be exponents", out)

    def test_numbers_behind_the_list_are_named(self):
        text = as_markdown(made_up()).replace("## References", "Others [41, 55].\n\n## References")
        self.assertIn("Not in the list: [41], [55].", self.run_main("check", self.file("x.md", text))[1])

    def test_broken_download(self):
        with mock.patch("frameshift.__main__.fetch", side_effect=http.client.IncompleteRead(b"")):
            code, out = self.run_main("check", "PMC123")
        self.assertEqual((code, "Cannot read PMC123" in out), (2, True))

    def test_installed_command_prints_every_title(self):
        name = self.file("x.md", as_markdown(made_up()).replace("# Made up", "# \u4e2d\u6587"))
        run = subprocess.run([sys.executable, "-c", "import sys; from frameshift.__main__ import main; sys.exit(main())", "check", name],
                             capture_output=True, cwd=Path(__file__).parents[1], env={**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"})
        self.assertEqual((run.returncode, run.stderr), (0, b""))

    def test_place_that_cannot_be_written(self):
        code, out = self.run_main("check", self.file("good.md", as_markdown(made_up())), "--page", self.folder)
        self.assertEqual(code, 2)
        self.assertIn("Cannot write", out)

    def test_demo_needs_no_network(self):
        code, out = self.run_main("demo", "--no-browser", "--out", self.folder / "page.html")
        self.assertEqual(code, 0)
        self.assertGreater((self.folder / "page.html").stat().st_size, 100_000)


if __name__ == "__main__":
    unittest.main()
