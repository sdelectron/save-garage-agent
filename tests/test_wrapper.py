import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from save_garage_agent.client import SaveGarageClient
from save_garage_agent.errors import WrapperError
from save_garage_agent.safety import ApprovalGate, AuditLog, BackupManager
from save_garage_agent.service import WrapperService
from save_garage_agent import mcp_tools

# Invented fixtures shaped like docs/API.md. No real save data.
STATE = {"selectionId": "sel1", "version": "1.57.0", "job": {"status": "done"},
         "slots": [{"file": "SARC0015", "subtitle": "Test Mission", "savedAt": None,
                    "modified": False, "size": 1000,
                    "items": [{"inv": 0, "idx": 10, "kind": "bank", "value": 5000, "max": 500000,
                               "maxStacks": 9000000}],
                    "ammo": []}]}
GARAGE = {"freeSpots": 2,
          "catalogue": [{"model": "aaaa0001", "label": "Test Comet", "name": "comet",
                         "class": "Sports", "tag": "garage_seen"},
                        {"model": "bbbb0002", "label": "Test Tank", "name": "tank",
                         "class": "Military", "tag": "garage_unseen"}],
          "properties": [{"id": "cccc0003", "label": "Test Garage", "kind": "garage",
                          "owned": False, "experimental": False}],
          "spots": [{"id": "cccc0003:0", "label": "Test Garage", "index": 0, "free": True}],
          "vehicles": []}
MODS = {"models": {"aaaa0001": [{"slot": "spoiler", "label": "Spoiler", "nullable": True,
                                 "options": ["dddd0004"]}]},
        "names": {"dddd0004": "Carbon Spoiler"}}
GARMENTS = {"outfits": [{"id": "j-1111aaaa", "who": "jason", "name": "Jumpsuit"}]}
ITEMS = {"items": [{"id": "eeee0005", "k": "clothing", "c": "LJ", "cat": "tops",
                    "tg": ["game"], "n": "garment_test", "t": "Test Tee"}]}

def transport(method, url, headers, body):
    assert headers.get("X-SaveGarage-Token") == "test-token"
    if url.endswith("/api/state"): return 200, STATE
    if "/api/garage/mods" in url: return 200, MODS
    if "/api/garage" in url: return 200, GARAGE
    if url.endswith("/api/garments"): return 200, GARMENTS
    if url.endswith("/api/items/catalog"): return 200, ITEMS
    if url.endswith("/api/patch"): return 200, {"job": 1}
    if "/api/xbox-cloud/upload" in url:
        assert json.loads(body) == {"confirmed": True}
        return 200, {"job": 2}
    return 404, {"error": "not_found", "detail": url}

def make_service():
    client = SaveGarageClient(token="test-token", transport=transport)
    return WrapperService(client, audit=AuditLog(), approvals=ApprovalGate(),
                          backups=BackupManager(lambda slot, reason: "backup-1"))

class TestWrapper(unittest.TestCase):
    def test_list_saves(self):
        out = make_service().list_saves()
        self.assertTrue(out["ok"]); self.assertEqual(out["saves"][0]["slot"], "SARC0015")

    def test_raw_id_rejected(self):
        svc = make_service()
        with self.assertRaises(WrapperError) as cm:
            svc.propose_edit("SARC0015", [{"kind": "garage_add", "vehicle": "aaaa0001"}])
        self.assertEqual(cm.exception.code, "raw_id_rejected")

    def test_money_propose_and_apply(self):
        svc = make_service()
        p = svc.propose_edit("SARC0015", [{"kind": "set_money", "account": "bank", "amount": 100000}])
        self.assertIn("5000 -> 100000", p["diff"][0])
        with self.assertRaises(WrapperError):  # no approval
            svc.apply_edit(p["proposal_id"], "bogus")
        token = svc.approvals.mint(p["proposal_hash"], "write")
        out = svc.apply_edit(p["proposal_id"], token)
        self.assertTrue(out["ok"]); self.assertEqual(out["backup_id"], "backup-1")
        with self.assertRaises(WrapperError):  # single-use
            svc.apply_edit(p["proposal_id"], token)

    def test_money_out_of_range(self):
        with self.assertRaises(WrapperError) as cm:
            make_service().propose_edit("SARC0015",
                [{"kind": "set_money", "account": "bank", "amount": 999999999}])
        self.assertEqual(cm.exception.code, "out_of_range")

    def test_garage_add_with_valid_mod(self):
        svc = make_service()
        p = svc.propose_edit("SARC0015",
            [{"kind": "garage_add", "vehicle": "Test Comet", "spot": "Test Garage spot 1",
              "plate": "ABC DEF", "mods": {"Spoiler": "Carbon Spoiler"}}],
            allow_experimental=True)
        self.assertIn("Test Comet", p["diff"][0])
        self.assertIn("garage mods", p["experimental"])

    def test_garage_wrong_mod_refused(self):
        with self.assertRaises(WrapperError) as cm:
            make_service().propose_edit("SARC0015",
                [{"kind": "garage_add", "vehicle": "Test Comet",
                  "mods": {"Spoiler": "Nonexistent Wing"}}], allow_experimental=True)
        self.assertEqual(cm.exception.code, "mod_unknown_part")

    def test_experimental_gated(self):
        with self.assertRaises(WrapperError) as cm:
            make_service().propose_edit("SARC0015",
                [{"kind": "garage_add", "vehicle": "Test Tank"}])
        self.assertEqual(cm.exception.code, "experimental_requires_confirmation")

    def test_outfit_and_garment_by_name(self):
        svc = make_service()
        p = svc.propose_edit("SARC0015",
            [{"kind": "add_outfit", "character": "jason", "outfit": "Jumpsuit"},
             {"kind": "add_garment", "character": "lucia", "garment": "Test Tee"}],
            allow_experimental=True)
        self.assertEqual(len(p["diff"]), 2)

    def test_send_requires_separate_approval(self):
        svc = make_service()
        with self.assertRaises(WrapperError):
            svc.xbox_send("bogus", "hash1")
        token = svc.approvals.mint("hash1", "send")
        self.assertTrue(svc.xbox_send(token, "hash1")["ok"])

    def test_audit_redacts_secrets(self):
        log = AuditLog(); log.record("agent", "x", {"token": "abc", "diff": ["a"]})
        self.assertNotIn("token", log.entries[0]["detail"])

    def test_mcp_dispatch(self):
        out = mcp_tools.dispatch(make_service(), "list_saves", {})
        self.assertTrue(out["ok"])
        self.assertFalse(mcp_tools.dispatch(make_service(), "nope", {})["ok"])

if __name__ == "__main__":
    unittest.main()
