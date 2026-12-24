import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from budget_app.cli import main


class CliTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_help(self):
        for argv in (["-help"], ["list", "-help"]):
            with self.subTest(argv=argv):
                with redirect_stdout(io.StringIO()) as out:
                    with self.assertRaises(SystemExit) as context:
                        main(argv)
                self.assertEqual(context.exception.code, 0)
                self.assertIn("usage:", out.getvalue())

    def test_unknown_command(self):
        code, _, err = self.run_cli("nothing")
        self.assertEqual(code, 2)
        self.assertIn("[오류]", err)
        self.assertIn("[힌트]", err)

    def test_datadir_before_and_after_command(self):
        before, after = self.data_dir / "a", self.data_dir / "b"
        self.run_cli("-datadir", str(before), "list")
        self.run_cli("list", "-datadir", str(after))
        self.assertTrue((before / "transactions.jsonl").exists())
        self.assertTrue((after / "transactions.jsonl").exists())

    def test_unexpected_error_goes_to_log_only(self):
        with mock.patch("budget_app.cli.initialize", side_effect=RuntimeError("boom")):
            code, out, err = self.run_cli("-datadir", str(self.data_dir), "list")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", out + err)
        log = (self.data_dir / "app.log").read_text(encoding="utf-8")
        self.assertIn("Traceback", log)

    def test_cancel(self):
        with mock.patch("budget_app.cli.initialize", side_effect=KeyboardInterrupt):
            code, _, _ = self.run_cli("-datadir", str(self.data_dir), "list")
        self.assertEqual(code, 130)


if __name__ == "__main__":
    unittest.main()