import sqlite3
from contextlib import closing

from test.integration.api_test_case import ApiTestCase


_tables = ("book_descriptions", "offers", "reviews", "images")
_seed_counts = {"book_descriptions": 6, "offers": 3, "reviews": 4, "images": 6}


def _counts(database):
    with closing(sqlite3.connect(database)) as db:
        return {table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in _tables}


class DemoSeedDisabledTest(ApiTestCase):
    demo_seed_value = None

    def test_direct_api_without_seed_creates_empty_tables(self):
        with closing(sqlite3.connect(self.database)) as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue(set(_tables).issubset(tables))
        self.assertEqual(_counts(self.database), dict.fromkeys(_tables, 0))

    def test_enabling_seed_after_empty_start_populates_existing_tables(self):
        self.stop_api(self.api)
        self.demo_seed_value = ""
        self.start_api()
        self.assertEqual(_counts(self.database), _seed_counts)


class DemoSeedEnabledTest(ApiTestCase):
    demo_seed_value = ""

    def test_empty_seed_value_populates_fresh_database(self):
        self.assertEqual(_counts(self.database), _seed_counts)

    def test_restart_does_not_duplicate_samples_or_replace_saved_content(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE book_descriptions SET author = 'Автор' WHERE id = 1")
            db.execute("UPDATE images SET content = ? WHERE filename = 'war-and-peace.svg'", (b"custom",))
        self.stop_api(self.api)
        self.start_api()
        self.assertEqual(_counts(self.database), _seed_counts)
        with closing(sqlite3.connect(self.database)) as db:
            data = db.execute("""
                SELECT b.author, i.content FROM book_descriptions b
                JOIN images i ON i.filename = b.cover_file_name WHERE b.id = 1
            """).fetchone()
        self.assertEqual(data, ("Автор", b"custom"))
