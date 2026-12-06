"""End to end over an in-memory index: SQL, functions and filters together."""
import json
import sqlite3
import unittest
import zlib

from src import index, render, search

ROWS = [  # id, ts, chat, sender, kind, text, filename, extra
    (1, 1000, 1, "Ana", "text", "Vamos no churrasco sábado?", None, None),
    (2, 2000, 1, "Bruno", "text", "Reservei o voo LA-3021", None, None),
    (3, 3000, 2, "me", "document", None, "booking.pdf", None),
    (4, 4000, 2, "Carla", "poll", "Onde?", None, {"poll": [["Praia", 2], ["Sítio", 1]]}),
    (5, 5000, 1, "Ana", "system", "Ana entrou", None, None),
]


class Query(unittest.TestCase):
    schema = index.SCHEMA

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.executescript(self.schema)
        self.conn.execute("ATTACH DATABASE ':memory:' AS tr")
        self.conn.executescript(index.TRANSCRIPTS_SCHEMA)
        search.register(self.conn)
        for pk, ts, chat, sender, kind, text, filename, extra in ROWS:
            msg = {"text": text, "filename": filename, "extra": extra}
            norm = index.fts_body(msg)
            self.conn.execute(
                "INSERT INTO msgs (id, ts, chat_id, sender, kind, text, norm, filename, extra) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (pk, ts, chat, sender, kind, text, norm, filename,
                 json.dumps(extra) if extra else None))
            body = norm + ("\n" + index.fold("Flight LA-3021 seat 14C") if pk == 3 else "")
            self.conn.execute("INSERT INTO fts (rowid, text) VALUES (?, ?)", (pk, body))
        self.conn.execute("INSERT INTO docs VALUES (3, 'ok', 2, 23, ?)",
                          (zlib.compress(b"Flight LA-3021 seat 14C"),))
        self.conn.row_factory = sqlite3.Row

    def tearDown(self):
        self.conn.close()

    def ids(self, **kw):
        rows, total = search.run(self.conn, search.Query(**kw), 0)
        self.assertEqual(total, len(rows))
        return [r["id"] for r in rows]

    def test_accent_insensitive_substring(self):
        self.assertEqual(self.ids(terms=["sabado"]), [1])
        self.assertEqual(self.ids(terms=["CHURRAS"]), [1])

    def test_codes_match_in_messages_and_documents(self):
        self.assertEqual(self.ids(terms=["la 3021"]), [2, 3])

    def test_document_text_and_poll_options_are_searched(self):
        self.assertEqual(self.ids(terms=["seat 14c"]), [3])
        self.assertEqual(self.ids(terms=["sitio"]), [4])

    def test_any_and_short_terms(self):
        self.assertEqual(self.ids(terms=["praia", "voo"], any_term=True), [2, 4])
        self.assertEqual(self.ids(terms=["14"]), [3])

    def test_filters_and_system_rows(self):
        self.assertEqual(self.ids(senders=["ana"]), [1])  # system row hidden
        self.assertEqual(self.ids(chat_ids=[2], since=3500), [4])
        self.assertEqual(search.count(self.conn, search.Query(kinds=["system"])), 1)

    def test_transcripts_are_searched(self):
        self.conn.execute("INSERT INTO msgs (id, ts, chat_id, sender, kind) "
                          "VALUES (6, 6000, 1, 'Bruno', 'audio')")
        index.save_transcript(self.conn, 6, {"text": "Chego às três da tarde"}, "api", 1.0)
        self.assertEqual(self.ids(terms=["tres da tarde"]), [6])

    def test_chat_names_match_without_punctuation(self):
        self.conn.execute("INSERT INTO chats (id, name, norm) VALUES (3, ?, ?)",
                          ("SCHOOL'S 📚", index.fold("SCHOOL'S 📚")))
        chats, fuzzy = search.find_chats(self.conn, ["schools"])
        self.assertEqual(([c[0] for c in chats], fuzzy), ([3], False))

    def test_hidden_chats_only_when_named(self):
        self.conn.execute("INSERT INTO chats (id, name, hidden) VALUES (2, 'Muted', 1)")
        self.assertEqual(self.ids(terms=["sitio"]), [])
        self.assertEqual(self.ids(terms=["sitio"], chat_ids=[2]), [4])

    def test_summary_and_context(self):
        s = search.summary(self.conn, search.Query(chat_ids=[1]))
        self.assertEqual(s["total"], 2)
        self.assertEqual([r["id"] for r in search.around(self.conn, 2, 5, 5)], [1, 2])

    def test_counts_per_group_and_per_term(self):
        self.conn.executemany("INSERT INTO chats (id, name) VALUES (?, ?)",
                              [(1, "Ana"), (2, "Beach trip")])
        self.assertEqual(search.count_by(self.conn, search.Query(), "chat"),
                         [("Ana", 2), ("Beach trip", 2)])
        self.assertEqual(search.count_by(self.conn, search.Query(terms=["la3021"]), "type"),
                         [("document", 1), ("text", 1)])
        self.assertEqual(len(search.count_by(self.conn, search.Query(), "weekday")), 1)
        self.assertEqual(search.term_counts(self.conn, search.Query(terms=["voo", "praia", "zzz"])),
                         [("voo", 1), ("praia", 1), ("zzz", 0)])

    def test_document_excerpt_without_a_hit(self):
        row = index.row_dict(self.conn.execute("SELECT * FROM msgs WHERE id = 3").fetchone())
        plain = render.Renderer(self.conn, render.Style(False))
        self.assertIsNone(plain.snippet(row))
        long = render.Renderer(self.conn, render.Style(False), excerpts={3})
        self.assertEqual(long.snippet(row), "in file (23 chars): Flight LA-3021 seat 14C")
        hit = render.Renderer(self.conn, render.Style(False), terms=["seat"])
        self.assertEqual(hit.snippet(row), "in file: ...Flight LA-3021 seat 14C...")


class QueryOnOldSqlite(Query):
    """The same queries with the FTS table used on SQLite < 3.43."""
    schema = index.SCHEMA.replace(index.FTS_OPTIONS, "tokenize='trigram', detail=none")


if __name__ == "__main__":
    unittest.main()
