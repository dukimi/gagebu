import inspect
import tempfile
import unittest
from pathlib import Path

from budget_app import repositories as repo
from budget_app.errors import CorruptedFileError
from budget_app.models import Transaction


def make(transaction_id: str) -> Transaction:
    return Transaction(
        id=transaction_id,
        type="expense",
        date="2024-01-15",
        amount=1000,
        category="food",
        memo="점심",
    )


class RepositoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "data"
        repo.initialize(self.data_dir)
        self.transactions = repo.TransactionRepository(self.data_dir)

    def add(self) -> Transaction:
        transaction = make(self.transactions.next_id())
        self.transactions.append(transaction)
        return transaction

    def test_initialize(self):
        for name in repo.DATA_FILES:
            self.assertTrue((self.data_dir / name).exists())
        categories = repo.CategoryStore(self.data_dir).load()
        self.assertEqual(categories, list(repo.DEFAULT_CATEGORIES))
        self.assertFalse(repo.initialize(self.data_dir))

    def test_saved_transaction_is_read_again(self):
        saved = self.add()
        reopened = repo.TransactionRepository(self.data_dir)
        self.assertEqual(list(reopened.iter_all()), [saved])

    def test_iter_all_is_generator(self):
        self.assertTrue(inspect.isgenerator(self.transactions.iter_all()))

    def test_failed_write_keeps_original(self):
        self.add()
        before = self.transactions.path.read_bytes()

        def broken():
            yield make("TX-000009")
            raise RuntimeError("중간에 실패")

        with self.assertRaises(RuntimeError):
            self.transactions.replace_all(broken())
        self.assertEqual(self.transactions.path.read_bytes(), before)
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

    def test_id_is_not_reused(self):
        first = self.add()
        self.add()
        self.transactions.replace_all(
            t for t in self.transactions.iter_all() if t.id == first.id
        )
        self.assertEqual(self.add().id, "TX-000003")

    def test_corrupted_line_is_reported(self):
        self.add()
        with self.transactions.path.open("a", encoding="utf-8") as file:
            file.write("{깨진 줄\n")
        with self.assertRaises(CorruptedFileError) as context:
            list(self.transactions.iter_all())
        self.assertIn("transactions.jsonl 2행", context.exception.message)

    def test_append_after_missing_newline(self):
        self.add()
        text = self.transactions.path.read_text(encoding="utf-8")
        self.transactions.path.write_text(text.rstrip("\n"), encoding="utf-8")
        self.add()
        self.assertEqual(len(list(self.transactions.iter_all())), 2)


if __name__ == "__main__":
    unittest.main()