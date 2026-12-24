"""Verify deterministic DB handle release on success and transaction errors.
Holding an explicit connection reference avoids relying on GC/finalization.
"""
import datetime
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import Store
from extras import Reminders


class SqliteLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "data")
        self.reminders = Reminders(self.store.db)

    def assert_closed(self, conn):
        with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
            conn.execute("SELECT 1")

    def test_store_commits_and_closes(self):
        with self.store.conn() as conn:
            conn.execute("INSERT INTO memory VALUES (?, ?, ?)", ("test", "note", 1))
        self.assert_closed(conn)
        self.assertEqual(self.store.memory()[0]["content"], "note")

    def test_store_rolls_back_and_closes(self):
        with self.assertRaisesRegex(RuntimeError, "rollback"):
            with self.store.conn() as conn:
                conn.execute("INSERT INTO memory VALUES (?, ?, ?)", ("test", "note", 1))
                raise RuntimeError("rollback")
        self.assert_closed(conn)
        self.assertEqual(self.store.memory(), [])

    def test_reminders_commit_and_close(self):
        with self.reminders._conn() as conn:
            conn.execute("INSERT INTO reminders VALUES (?, ?, ?, ?, 1)",
                         ("test", "reminder", 1, "once"))
        self.assert_closed(conn)
        self.assertEqual(self.reminders.list()[0]["id"], "test")

    def test_reminders_roll_back_and_close(self):
        with self.assertRaisesRegex(RuntimeError, "rollback"):
            with self.reminders._conn() as conn:
                conn.execute("INSERT INTO reminders VALUES (?, ?, ?, ?, 1)",
                             ("test", "reminder", 1, "once"))
                raise RuntimeError("rollback")
        self.assert_closed(conn)
        self.assertEqual(self.reminders.list(), [])

    def test_all_public_db_operations_close_handles(self):
        real_connect = sqlite3.connect
        handles = []

        def track(*args, **kwargs):
            conn = real_connect(*args, **kwargs)
            handles.append(conn)
            return conn

        with patch("sqlite3.connect", side_effect=track):
            store = Store(Path(self.tmp.name) / "another")
            reminders = Reminders(store.db)
            chat = store.new_chat()
            store.add_message(chat, "user", "hello")
            store.chats()
            store.messages(chat)
            store.add_memory("note")
            note_id = store.memory()[0]["id"]
            store.delete_memory(note_id)
            store.delete_chat(chat)
            when = (datetime.datetime.now() + datetime.timedelta(hours=1)).isoformat()
            reminders.add("test", when)
            rid = reminders.list()[0]["id"]
            reminders.due()
            reminders.delete(rid)
        self.assertGreater(len(handles), 15)
        for conn in handles:
            self.assert_closed(conn)
        # On Windows this also checks that no DB file is locked by a Python connection.
        store.db.unlink()
        self.assertFalse(store.db.exists())


if __name__ == "__main__":
    unittest.main()
