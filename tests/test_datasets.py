from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from server.datasets import load_files, read_demo, seed


class DatasetSeedTests(unittest.TestCase):
    def test_repeat_seed_preserves_unrelated_data_and_holds_out_evaluation(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "app.sqlite3"
            data = load_files()
            seed(path, data)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE citizen_notes (note TEXT)")
                db.execute("INSERT INTO citizen_notes VALUES ('keep')")
            seed(path, data)
            catalog = read_demo(path)
            self.assertEqual(catalog["reports"], data[2]["demo"])
            self.assertEqual({d["id"] for d in catalog["directory"]["departments"]},
                             {d["id"] for d in data[1]["departments"]})
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(db.execute("SELECT * FROM citizen_notes").fetchall(), [("keep",)])
                self.assertEqual(dict(db.execute("SELECT split,count(*) FROM fixture_report GROUP BY split")),
                                 {"demo": 150, "evaluation": 30})

    def test_seed_rolls_back_partial_replacement(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "app.sqlite3"
            data = load_files()
            seed(path, data)
            previous = read_demo(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("""CREATE TRIGGER simulate_failure BEFORE INSERT ON fixture_report
                              WHEN NEW.id = 'E-002' BEGIN SELECT RAISE(ABORT,'interrupted'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                seed(path, data)
            self.assertEqual(read_demo(path), previous)

    def test_invalid_jurisdiction_and_cross_split_link_rejected_before_writing(self):
        for field, value in (("department_ids", ["TRV-water-rural"]), ("distinct_from", ["E-INC-001"])):
            with self.subTest(field=field), TemporaryDirectory() as folder:
                data = load_files()
                data[2]["demo"][0]["expected"][field] = value
                path = Path(folder) / "app.sqlite3"
                with self.assertRaises(ValueError):
                    seed(path, data)
                self.assertFalse(path.exists())
