import os
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

import backup


class ConnectionStringTests(unittest.TestCase):
    def test_converts_npgsql_connection_string(self):
        result = backup.pg_environment(
            'Host=db.example.com;Port=5433;Database=club;User Id=app;'
            'Password="a;b=""c""";SSL Mode=VerifyFull;Pooling=true;')
        self.assertEqual(result["PGHOST"], "db.example.com")
        self.assertEqual(result["PGPORT"], "5433")
        self.assertEqual(result["PGDATABASE"], "club")
        self.assertEqual(result["PGUSER"], "app")
        self.assertEqual(result["PGPASSWORD"], 'a;b="c"')
        self.assertEqual(result["PGSSLMODE"], "verify-full")
        self.assertEqual(result["PGSSLROOTCERT"], backup.CA_BUNDLE)

    def test_rejects_invalid_values(self):
        for value in ("not a connection string", "Database=club"):
            with self.subTest(value), self.assertRaises(backup.ConfigError):
                backup.pg_environment(value)


class ScheduleTests(unittest.TestCase):
    def test_last_scheduled(self):
        zone = ZoneInfo("Asia/Shanghai")
        planned = datetime(2026, 12, 24, 3, 30, tzinfo=zone)
        for now, expected in (
                (datetime(2026, 12, 24, 3, 30, tzinfo=zone), planned),
                (datetime(2026, 12, 25, 3, 29, tzinfo=zone), planned),
                (datetime(2026, 12, 25, 3, 31, tzinfo=zone), planned.replace(day=25))):
            with self.subTest(now):
                self.assertEqual(backup.last_scheduled(now, (3, 30)), expected)

    def test_parse_clock(self):
        self.assertEqual(backup.parse_clock("03:30"), (3, 30))
        for value in ("24:00", "3", "03:60"):
            with self.subTest(value), self.assertRaises(backup.ConfigError):
                backup.parse_clock(value)

    def test_retries_then_sends_one_email(self):
        with mock.patch.object(backup, "run_once", side_effect=RuntimeError("boom")) as run, \
                mock.patch.object(backup, "notify_failure") as notify, \
                mock.patch.object(backup.time, "sleep"):
            backup.attempt_with_retries()
        self.assertEqual(run.call_count, backup.ATTEMPTS)
        notify.assert_called_once()


class DumpTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_sqlite_dump_includes_wal_and_keeps_recent_copies(self):
        source = self.root / "Data.db"
        live = sqlite3.connect(source)
        self.addCleanup(live.close)
        live.execute("PRAGMA journal_mode=WAL")
        live.execute("CREATE TABLE Students (Name TEXT)")
        live.execute("INSERT INTO Students VALUES ('张三')")
        live.commit()
        folder = self.root / "work" / "db"
        folder.mkdir(parents=True)
        for day in range(1, 6):
            (folder / f"iosclub_2020-01-0{day}T000000Z.db").touch()
        with mock.patch.object(backup, "WORK_DIR", self.root / "work"), \
                mock.patch.dict(os.environ, {"SQL": "", "SQLITE_DB_PATH": str(source)}):
            target, kind = backup.dump_database()
        self.assertEqual(kind, "sqlite")
        copy = sqlite3.connect(target)
        self.addCleanup(copy.close)
        self.assertEqual(copy.execute("SELECT Name FROM Students").fetchall(), [("张三",)])
        self.assertEqual(len(list(folder.iterdir())), backup.LOCAL_COPIES)

    def test_failed_dump_leaves_no_file(self):
        with mock.patch.object(backup, "WORK_DIR", self.root), \
                mock.patch.dict(os.environ, {"SQL": "Host=127.0.0.1;Port=1;Database=x;Username=x"}), \
                self.assertRaises(RuntimeError):
            backup.dump_database()
        self.assertEqual(list((self.root / "db").iterdir()), [])


class FinanceTests(unittest.TestCase):
    def test_one_bad_file_does_not_stop_the_rest(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("a.pdf", "b.pdf", "c.pdf"):
                Path(folder, name).write_text(name)
            storage = mock.Mock(prefix="backups/")
            storage.list.return_value = {}
            storage.upload.side_effect = lambda path, key: (_ for _ in ()).throw(
                PermissionError(f"denied: {path}")) if path.name == "b.pdf" else None
            with mock.patch.dict(os.environ, {"FINANCE_DIR": folder}), \
                    self.assertRaisesRegex(RuntimeError, "1 个文件没有备份.*b.pdf"):
                backup.backup_finance_files(storage)
        self.assertEqual(storage.upload.call_count, 3)

    def test_directory_outside_shared_volume_is_an_error(self):
        with mock.patch.dict(os.environ, {"FINANCE_DIR": "/data/finance"}), self.assertRaises(RuntimeError):
            backup.backup_finance_files(mock.Mock(prefix=""))


if __name__ == "__main__":
    unittest.main()
