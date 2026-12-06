import os
import sqlite3
import tempfile
import time
import unittest

from src import index


class Scope(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = index.CONFIG
        index.CONFIG = os.path.join(self.tmp.name, "config.ini")

    def tearDown(self):
        index.CONFIG = self.old
        self.tmp.cleanup()

    def test_spans(self):
        self.assertEqual(index.parse_span("60d"), 60 * 86400)
        self.assertEqual(index.parse_span(" 1Y "), 365 * 86400)
        self.assertEqual(index.parse_span("all"), "all")
        with self.assertRaises(ValueError):
            index.parse_span("forever")

    def test_everything_is_indexed_without_a_config(self):
        scopes = index.chat_scopes([{"id": 1, "jid": "a@s", "archived": 1}], 1000.0)
        self.assertEqual(scopes, {1: ("all", None, 0)})

    def test_chat_rule_beats_archived_beats_default(self):
        index.save_config("scope", {"default": "10d", "archived": "skip"})
        index.save_config("chats", {"kept@s.whatsapp.net": "all  # Ana",
                                    "old@g.us": "1y  # Old group"})
        chats = [{"id": 1, "jid": "kept@s.whatsapp.net", "archived": 1},
                 {"id": 2, "jid": "x@g.us", "archived": 1},
                 {"id": 3, "jid": "y@g.us", "archived": 0},
                 {"id": 4, "jid": "old@g.us", "archived": 0}]
        now = 100 * 86400.0
        scopes = index.chat_scopes(chats, now)
        self.assertEqual(scopes[1], ("all", None, 0))
        self.assertEqual(scopes[2], ("skip", float("inf"), 0))
        self.assertEqual(scopes[3], ("10d", now - 10 * 86400, 0))
        self.assertEqual(scopes[4][0], "1y")

    def test_muted_chats_can_be_hidden_but_stay_indexed(self):
        index.save_config("scope", {"default": "60d", "muted": "hide", "archived": "skip"})
        now = 100 * 86400.0
        scopes = index.chat_scopes([
            {"id": 1, "jid": "a@g.us", "archived": 0, "muted": 1},
            {"id": 2, "jid": "b@g.us", "archived": 1, "muted": 1}], now)
        self.assertEqual(scopes[1], ("hide", now - 60 * 86400, 1))
        self.assertEqual(scopes[2][:2], ("skip", float("inf")))  # archived wins


if __name__ == "__main__":
    unittest.main()


class Usage(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.executescript(index.SCHEMA)
        self.conn.execute("ATTACH DATABASE ':memory:' AS tr")
        self.conn.executescript(index.TRANSCRIPTS_SCHEMA)
        self.conn.executemany("INSERT INTO chats (id, name, jid) VALUES (?, ?, ?)",
                              [(1, "Ana", "1@s"), (2, "Beach trip", "2@g")])

    def tearDown(self):
        self.conn.close()

    def test_named_chats_are_counted(self):
        index.mark_used(self.conn, [1])
        index.mark_used(self.conn, [1, 2])
        got = index.usage(self.conn)
        self.assertAlmostEqual(got[1], 2, places=3)
        self.assertAlmostEqual(got[2], 1, places=3)

    def test_old_uses_fade(self):
        old = time.time() - index.USAGE_HALF_LIFE
        self.conn.execute("INSERT INTO tr.usage VALUES ('1@s', 4, ?)", (old,))
        self.assertAlmostEqual(index.usage(self.conn)[1], 2, places=3)
        index.mark_used(self.conn, [1])
        self.assertAlmostEqual(index.usage(self.conn)[1], 3, places=3)
