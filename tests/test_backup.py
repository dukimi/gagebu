import io
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

from budget_app.cli import main
from budget_app.models import Transaction
from budget_app.repositories import (
    DATA_FILES,
    TransactionRepository,
    create_backup,
    initialize,
)

NOW = datetime(2024, 1, 31, 9, 30, 12)


class BackupTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"
        initialize(self.data_dir)
        self.repository = TransactionRepository(self.data_dir)
        self.repository.append(
            Transaction("TX-000001", "expense", "2024-01-15", 1000, "food")
        )

    def test_name_and_contents(self):
        path = create_backup(self.data_dir, NOW)
        self.assertEqual(path.name, "backup-20240131-093012.zip")
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(DATA_FILES))

    def test_same_second_keeps_both(self):
        first = create_backup(self.data_dir, NOW)
        second = create_backup(self.data_dir, NOW)
        self.assertEqual(second.name, "backup-20240131-093012-1.zip")
        self.assertTrue(first.exists() and second.exists())

    def test_restore(self):
        saved = list(self.repository.iter_all())
        path = create_backup(self.data_dir, NOW)
        for name in DATA_FILES:
            (self.data_dir / name).unlink()
        with zipfile.ZipFile(path) as archive:
            archive.extractall(self.data_dir)
        self.assertEqual(list(self.repository.iter_all()), saved)

    def test_command(self):
        with redirect_stdout(io.StringIO()) as out:
            code = main(["backup", "-datadir", str(self.data_dir)])
        self.assertEqual(code, 0)
        self.assertIn("[백업 완료]", out.getvalue())
        self.assertEqual(len(list((self.data_dir / "backups").glob("*.zip"))), 1)


if __name__ == "__main__":
    unittest.main()