import json
import random
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
from contextlib import closing
import urllib.request
from pathlib import Path

from lorcana.server import make_server


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = make_server(Path(self.tmp.name), port=8765)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def call(self, method, path, body=None, expect=200):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as res:
                status, payload = res.status, res.read()
        except urllib.error.HTTPError as err:
            with err:
                status, payload = err.code, err.read()
        self.assertEqual(status, expect, payload)
        return json.loads(payload)

    def act(self, tid, action, expect=200, **params):
        return self.call("POST", f"/api/tournaments/{tid}/actions", {"action": action, **params}, expect)

    def test_pages_are_served(self):
        for path in ("/", "/timer", "/static/app.js", "/static/common.js", "/static/style.css", "/static/timer.js"):
            with urllib.request.urlopen(self.base + path) as res:
                self.assertEqual(res.status, 200, path)

    def test_full_event(self):
        rng = random.Random(4)
        v = self.call("POST", "/api/tournaments", {"name": "Store Champs", "top_cut_size": 4}, expect=201)
        tid = v["id"]
        v = self.act(tid, "add_players", names="\n".join(f"Player {i}" for i in range(1, 10)))
        self.assertEqual((len(v["tournament"]["players"]), v["swiss_rounds_target"]), (9, 4))

        for _ in range(v["swiss_rounds_target"]):
            v = self.act(tid, "pair_next_round")
            self.assertFalse(v["timer"]["running"])
            for m in v["tournament"]["rounds"][-1]["matches"]:
                if m["result"] is None:
                    a, b = rng.choice([(2, 0), (2, 1), (1, 2), (0, 2), (1, 1)])
                    v = self.act(tid, "report_result", match_id=m["id"], p1_wins=a, p2_wins=b)

        v = self.act(tid, "start_top_cut")
        while v["phase"] != "complete":
            for m in v["tournament"]["rounds"][-1]["matches"]:
                v = self.act(tid, "report_result", match_id=m["id"], p1_wins=2, p2_wins=1)
            if v["phase"] != "complete":
                v = self.act(tid, "advance_top_cut")
        self.assertIsNotNone(v["champion"])

        # Undo steps back through the final result.
        v = self.act(tid, "undo")
        self.assertEqual(v["phase"], "topcut")

        # Export, then import as a new tournament.
        with urllib.request.urlopen(f"{self.base}/api/tournaments/{tid}/export") as res:
            exported = json.loads(res.read())
        imported = self.call("POST", "/api/import", exported, expect=201)
        self.assertNotEqual(imported["id"], tid)
        self.assertEqual(imported["tournament"], v["tournament"])

        listed = self.call("GET", "/api/tournaments")
        self.assertEqual(len(listed), 2)

    def test_rule_errors_come_back_as_messages(self):
        tid = self.call("POST", "/api/tournaments", {"name": "Test"}, expect=201)["id"]
        err = self.act(tid, "pair_next_round", expect=400)
        self.assertIn("2 active players", err["error"])
        err = self.act(tid, "report_result", expect=400, match_id="nope", p1_wins="2", p2_wins=0)
        self.assertIn("whole number", err["error"])
        self.assertEqual(self.act(tid, "undo", expect=400)["error"], "Nothing to undo.")
        self.call("GET", "/api/tournaments/doesnotexist", expect=404)
        self.call("GET", "/api/tournaments/../../etc", expect=404)

    def test_pairing_edits(self):
        """LTM-70: swap, rematch warning, table numbers, late player, re-pair and undo through the API."""
        tid = self.call("POST", "/api/tournaments", {"name": "Edits"}, expect=201)["id"]
        self.act(tid, "add_players", names="Ana\nBo\nCy\nDee")
        v = self.act(tid, "pair_next_round")
        for m in v["tournament"]["rounds"][0]["matches"]:
            v = self.act(tid, "report_result", match_id=m["id"], p1_wins=2, p2_wins=0)
        v = self.act(tid, "pair_next_round")

        # Find a swap that recreates a round 1 match: give A's round 2 opponent's seat to A's round 1 opponent.
        r1, r2 = (r["matches"] for r in v["tournament"]["rounds"])
        a = r2[0]["p1"]
        a_now = r2[0]["p2"]
        a_before = next(m["p2"] if m["p1"] == a else m["p1"] for m in r1 if a in (m["p1"], m["p2"]))
        before_swap = v["tournament"]

        # Rematch: the server asks for confirmation (409) and changes nothing.
        err = self.act(tid, "swap_players", expect=409, player_a=a_now, player_b=a_before)
        self.assertTrue(err["needs_confirmation"])
        self.assertIn("already played in round 1", err["error"])
        self.assertEqual(self.call("GET", f"/api/tournaments/{tid}")["tournament"], before_swap)

        # Confirmed: the swap goes through, and Undo puts it back.
        v = self.act(tid, "swap_players", player_a=a_now, player_b=a_before, allow_rematch=True)
        self.assertEqual(v["tournament"]["rounds"][1]["matches"][0]["p2"], a_before)  # A now faces their round 1 opponent
        v = self.act(tid, "undo")
        self.assertEqual(v["tournament"], before_swap)

        # Table numbers: moving table 2 to table 1 swaps the two matches.
        second = r2[1]["id"]
        v = self.act(tid, "set_table_number", match_id=second, table=1)
        tables = {m["id"]: m["table"] for m in v["tournament"]["rounds"][1]["matches"]}
        self.assertEqual((tables[second], tables[r2[0]["id"]]), (1, 2))
        self.assertIn("whole number", self.act(tid, "set_table_number", expect=400, match_id=second, table=0)["error"])

        # Late player: no bye this round, so they get it. Then re-pair the round with them in it.
        v = self.act(tid, "add_player", name="Eve")
        eve = next(p["id"] for p in v["tournament"]["players"] if p["name"] == "Eve")
        v = self.act(tid, "add_to_current_round", player_id=eve)
        bye = [m for m in v["tournament"]["rounds"][1]["matches"] if m["p2"] is None]
        self.assertEqual([m["p1"] for m in bye], [eve])
        v = self.act(tid, "repair_round")
        seated = {p for m in v["tournament"]["rounds"][1]["matches"] for p in (m["p1"], m["p2"]) if p}
        self.assertEqual(len(seated), 5)

    def test_timer(self):
        tid = self.call("POST", "/api/tournaments", {"name": "Test", "round_minutes": 30}, expect=201)["id"]
        v = self.act(tid, "timer_start")
        self.assertTrue(v["timer"]["running"])
        v = self.act(tid, "timer_pause")
        self.assertFalse(v["timer"]["running"])
        self.assertLessEqual(v["timer"]["remaining"], 1800)
        v = self.act(tid, "timer_add", seconds=60)
        self.assertGreater(v["timer"]["remaining"], 1800)
        v = self.act(tid, "timer_reset")
        self.assertEqual(v["timer"]["remaining"], 1800)
        # Changing the round length updates an untouched timer.
        v = self.act(tid, "update_settings", round_minutes=45)
        self.assertEqual(v["timer"]["remaining"], 2700)

    def test_delete_keeps_data_in_database(self):
        tid = self.call("POST", "/api/tournaments", {"name": "Test"}, expect=201)["id"]
        self.call("DELETE", f"/api/tournaments/{tid}")
        self.call("GET", f"/api/tournaments/{tid}", expect=404)
        self.assertEqual(self.call("GET", "/api/tournaments"), [])
        with closing(sqlite3.connect(Path(self.tmp.name) / "lorcana.db")) as db:
            (deleted_at,) = db.execute("SELECT deleted_at FROM events WHERE event_id = ?", (tid,)).fetchone()
        self.assertIsNotNone(deleted_at)

    def test_store_date_and_inks(self):
        v = self.call("POST", "/api/tournaments", {"name": "T", "store": "Dragon's Den", "event_date": "2026-11-02"}, expect=201)
        self.assertEqual((v["tournament"]["store"], v["tournament"]["event_date"]), ("Dragon's Den", "2026-11-02"))
        v = self.act(v["id"], "add_player", name="Ariel")
        pid = v["tournament"]["players"][0]["id"]
        v = self.act(v["id"], "set_player_inks", player_id=pid, inks=["Steel", "Amber"])
        self.assertEqual(v["tournament"]["players"][0]["inks"], ["Amber", "Steel"])
        err = self.act(v["id"], "set_player_inks", expect=400, player_id=pid, inks=["Purple"])
        self.assertIn("not a Lorcana ink", err["error"])
        self.assertEqual(v["inks"], ["Amber", "Amethyst", "Emerald", "Ruby", "Sapphire", "Steel"])

    def test_old_json_files_are_imported(self):
        # Simulate a tournament saved by the earlier JSON-file version.
        legacy = {"id": "abc123", "tournament": {"name": "Old Event", "settings": {"round_minutes": 50,
                  "swiss_rounds": None, "top_cut_size": 0}, "players": [], "rounds": [], "top_cut": None},
                  "timer": {"running": False, "ends_at": None, "remaining": 3000}, "history": []}
        (Path(self.tmp.name) / "abc123.json").write_text(json.dumps(legacy))
        other = make_server(Path(self.tmp.name), port=8800)
        other.server_close()
        names = [t["name"] for t in self.call("GET", "/api/tournaments")]
        self.assertIn("Old Event", names)
        self.assertTrue((Path(self.tmp.name) / "migrated-json" / "abc123.json").exists())


if __name__ == "__main__":
    unittest.main()
