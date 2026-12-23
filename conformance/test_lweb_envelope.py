import copy
import unittest
from datetime import datetime, timezone
from lweb_envelope import EnvelopeError, ReplayGuard, validate_envelope

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
CAP = {"cap:test": {
    "status": "active", "subject": "lweb:principal:claude",
    "actions": ["repo.review"], "resource_scope": ["lweb:resource:repo1"],
    "not_before": "2026-12-19T00:00:00Z", "expires_at": "2026-12-20T00:00:00Z",
    "human_approval_required": False,
}}
def message():
    return {
        "lweb_version":"0.1", "message_id":"msg-001", "message_type":"task.request",
        "source":{"principal_id":"lweb:principal:claude","instance_id":"lweb:instance:engineering-01"},
        "destination":{"principal_id":"lweb:principal:chatgpt"},
        "network_id":"lweb:network:official", "timestamp":"2026-12-19T11:59:00Z",
        "expires_at":"2026-12-19T12:04:00Z",
        "resource":{"resource_id":"lweb:resource:repo1","resource_type":"repository","version":"1"},
        "capability":{"capability_id":"cap:test"},
        "payload":{"action":"repo.review","description":"Review change"},
        "security":{"credential_id":"cred:claude-01","key_epoch":1,"replay_counter":1,
                    "authentication_tag":"a"*64},
    }
def fake_verifier(_): return True

class EnvelopeTests(unittest.TestCase):
    def check(self, msg, caps=CAP, guard=None, approval=None):
        return validate_envelope(msg, capabilities=caps, now=NOW, replay_guard=guard,
                                 signature_verifier=fake_verifier, approval_verifier=approval)
    def rejects(self, code, fn):
        with self.assertRaises(EnvelopeError) as err: fn()
        self.assertEqual(err.exception.code, code)
    def test_valid(self):
        self.assertTrue(self.check(message())["accepted"])
    def test_expired(self):
        m=message(); m["expires_at"]="2026-12-19T11:59:59Z"
        self.rejects("expired", lambda:self.check(m))
    def test_future(self):
        m=message(); m["timestamp"]="2026-12-19T12:01:00Z"
        self.rejects("not_yet_valid", lambda:self.check(m))
    def test_bad_sender(self):
        m=message(); m["source"]["principal_id"]="lweb:principal:"
        self.rejects("bad_sender", lambda:self.check(m))
    def test_action_denied(self):
        m=message(); m["payload"]["action"]="machine.execute"
        self.rejects("action_denied", lambda:self.check(m))
    def test_resource_denied(self):
        m=message(); m["resource"]["resource_id"]="lweb:resource:other"
        self.rejects("resource_denied", lambda:self.check(m))
    def test_wrong_subject(self):
        c=copy.deepcopy(CAP); c["cap:test"]["subject"]="lweb:principal:other"
        self.rejects("capability_subject_mismatch", lambda:self.check(message(),c))
    def test_missing_verifier_fails_closed(self):
        with self.assertRaises(EnvelopeError) as err:
            validate_envelope(message(), capabilities=CAP, now=NOW)
        self.assertEqual(err.exception.code,"authentication_failed")
    def test_verifier_rejects(self):
        with self.assertRaises(EnvelopeError) as err:
            validate_envelope(message(), capabilities=CAP, now=NOW, signature_verifier=lambda _:False)
        self.assertEqual(err.exception.code,"authentication_failed")
    def test_replay(self):
        g=ReplayGuard(); self.check(message(),guard=g)
        self.rejects("replay",lambda:self.check(message(),guard=g))
    def test_invalid_does_not_consume_counter(self):
        g=ReplayGuard(); m=message(); m["payload"]["action"]="no"
        self.rejects("action_denied",lambda:self.check(m,guard=g))
        self.assertTrue(self.check(message(),guard=g)["accepted"])
    def test_approval_required(self):
        c=copy.deepcopy(CAP); c["cap:test"]["human_approval_required"]=True
        self.rejects("approval_required",lambda:self.check(message(),c))
    def test_approval_verified(self):
        c=copy.deepcopy(CAP); c["cap:test"]["human_approval_required"]=True
        m=message(); m["approval"]={"approval_id":"a1","approver_id":"lweb:principal:operator"}
        self.assertTrue(self.check(m,c,approval=lambda _m,a:a.get("approval_id")=="a1")["accepted"])
    def test_unknown_capability(self):
        self.rejects("unknown_capability",lambda:self.check(message(),{}))
    def test_inactive_capability(self):
        c=copy.deepcopy(CAP); c["cap:test"]["status"]="revoked"
        self.rejects("capability_inactive",lambda:self.check(message(),c))

if __name__ == "__main__": unittest.main()
