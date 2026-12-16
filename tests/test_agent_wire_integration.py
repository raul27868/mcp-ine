import hashlib
import json
import sqlite3
import unittest
from time import monotonic
from unittest.mock import patch, Mock

from backend.agent.context import QueryContext
from backend.agent.llm_adapter import ProposalSession
from backend.llm.agent_transport import StageHTTP, wire_body
from backend.llm.openrouter import ProviderError
from backend.security.budget import BudgetDenied
from experiments import agent_wire_integration as d
from experiments import agent_query_budget as a
from experiments.agent_durable_query import Fixture,CANDIDATE


class WireTests(unittest.TestCase):
    def make(self):
        session=ProposalSession(QueryContext("owner","query"),d.population.QUESTION,CANDIDATE)
        self.addCleanup(session.close)
        return session

    def protocol(self,wire,body):
        return StageHTTP(factory=wire,key="fixture-not-a-key",deadline=monotonic()+10,
                         digest=hashlib.sha256(body).hexdigest(),pause=lambda _:None)

    def test_wire_structured_policy(self):
        a=self.make();body=json.loads(wire_body(a.prepare("structured"),CANDIDATE))
        self.assertEqual(body["model"],CANDIDATE.requested_model)
        self.assertEqual(body["provider"]["only"],["darkbloom/int4"])
        self.assertEqual(body["provider"]["max_price"],{"prompt":.03,"completion":.20})
        self.assertFalse(body["provider"]["allow_fallbacks"])
        self.assertNotIn("parallel_tool_calls",body)
        self.assertFalse(body["stream"])

    def test_no_tool_mode(self):
        with self.assertRaises(ProviderError):
            wire_body(self.make().prepare("tool"),CANDIDATE)

    def test_post_one_shot(self):
        c,g=a.fixture("interpret",route=CANDIDATE)
        w=d.ScriptedWire(c,g,None)
        body=wire_body(self.make().prepare("structured"),CANDIDATE)
        p=self.protocol(w,body)
        p.post_once(body)
        with self.assertRaises(ProviderError):
            p.post_once(body)
        self.assertEqual(w.methods,["POST"])

    def test_body_digest(self):
        body=wire_body(self.make().prepare("structured"),CANDIDATE)
        w=Mock();p=self.protocol(w,body)
        with self.assertRaises(ProviderError): p.post_once(body+b" ")
        with self.assertRaises(ProviderError): p.post_once(body)
        w.assert_not_called()

    def test_generation_requires_post(self):
        w=Mock();p=self.protocol(w,b"{}")
        with self.assertRaises(ProviderError): p.generation()
        w.assert_not_called()

    def test_http_timeout_never_repost(self):
        c,g=a.fixture("interpret",route=CANDIDATE)
        w=d.ScriptedWire(c,g,"post_timeout")
        p=self.protocol(w,b"{}")
        with self.assertRaises(ProviderError): p.post_once(b"{}")
        with self.assertRaises(ProviderError): p.post_once(b"{}")
        self.assertEqual(w.methods,["POST"])
        self.assertEqual(w.closed,1)

    def test_duplicate_json_rejected(self):
        c,g=a.fixture("interpret",route=CANDIDATE)
        w=d.ScriptedWire(c,g,None)
        with patch.object(d.Response,"read1",side_effect=[b'{"id":"gen-a","id":"gen-b"}',b'']):
            with self.assertRaises(ProviderError): self.protocol(w,b"{}").post_once(b"{}")

    def test_invalid_content_type(self):
        c,g=a.fixture("interpret",route=CANDIDATE)
        w=d.ScriptedWire(c,g,None)
        with patch.object(d.Response,"getheader",side_effect=lambda k,default=None:"text/html" if k=="Content-Type" else default):
            with self.assertRaises(ProviderError): self.protocol(w,b"{}").post_once(b"{}")

    def test_oversize_response(self):
        c,g=a.fixture("interpret",route=CANDIDATE)
        w=d.ScriptedWire(c,g,None)
        with patch("backend.llm.agent_transport.MAX_RESPONSE_BYTES",10):
            with self.assertRaises(ProviderError): self.protocol(w,b"{}").post_once(b"{}")

    def test_query_deadline_prevents_post(self):
        w=Mock();p=StageHTTP(factory=w,key="fixture-not-a-key",deadline=monotonic()-1,
                             digest=hashlib.sha256(b"{}").hexdigest(),pause=lambda _:None)
        with self.assertRaises(ProviderError): p.post_once(b"{}")
        w.assert_not_called()

    def test_post_marker_committed_before_callback(self):
        with Fixture(route_kind="candidate-labels") as f, f.lease(grant=True) as lease:
            body=b"{}"
            rid,_=a.reserve(lease,"interpret",quote=a.quote(model=CANDIDATE.requested_model),request_hash=hashlib.sha256(body).hexdigest())
            def send(payload):
                with sqlite3.connect(lease.budget.path) as db:
                    self.assertEqual(db.execute("SELECT state FROM journal WHERE id=?",(rid,)).fetchone(),("attempted",))
                    self.assertEqual(db.execute("SELECT stopped FROM control").fetchone(),(1,))
                return "fixture"
            self.assertEqual(lease.dispatch(rid,body,send),"fixture")
            with self.assertRaises(BudgetDenied): lease.dispatch(rid,body,Mock())

    def test_wrong_hash_never_calls_transport(self):
        with Fixture(route_kind="candidate-labels") as f, f.lease(grant=True) as lease:
            rid,_=a.reserve(lease,"interpret",quote=a.quote(model=CANDIDATE.requested_model))
            send=Mock()
            with self.assertRaises(BudgetDenied): lease.dispatch(rid,b"wrong",send)
            send.assert_not_called()
            self.assertEqual(lease.status()["post_markers"],0)

    def test_candidate_pin_persisted_after_reopen(self):
        with Fixture(route_kind="candidate-labels") as f:
            with f.lease(grant=True) as lease:
                self.assertEqual(lease.engine.route,CANDIDATE)
            with f.lease() as lease:
                self.assertEqual(lease.engine.route,CANDIDATE)

    def test_success_and_ledger(self):
        r=d.run_case("success")
        self.assertEqual(r["status"],"answered")
        self.assertEqual((r["post_fixture_calls"],r["get_fixture_calls"],r["mcp_fixture_calls"]),(6,6,5))
        self.assertEqual(r["fixture_ledger"]["spent_nano_usd"],360960)
        self.assertTrue(r["wire_hashes_match"])
        self.assertTrue(r["all_connections_closed"])

    def test_get_retry_only_404(self):
        r=d.run_case("delayed_lookup")
        self.assertEqual((r["post_fixture_calls"],r["get_fixture_calls"]),(6,7))
        r=d.run_case("lookup_error")
        self.assertEqual((r["post_fixture_calls"],r["get_fixture_calls"]),(4,4))

    def test_ambiguous_reservation_retained(self):
        for case in ("post_timeout","post_redirect","post_rate_limit","bad_json","charge_mismatch","byok"):
            with self.subTest(case=case):
                r=d.run_case(case)
                self.assertEqual(r["status"],"abstain")
                self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],790000)
                self.assertEqual(r["mcp_fixture_calls"],3)

    def test_terminal_late_recovery(self):
        r=d.run_case("lookup_unavailable")
        self.assertEqual(r["before_recovery"]["reserved_nano_usd"],790000)
        self.assertEqual(r["fixture_ledger"]["reserved_nano_usd"],0)
        self.assertFalse(r["recovery"]["proposal_may_continue"])
        self.assertEqual(r["mcp_fixture_calls"],3)

    def test_overrun_settled_no_continuation(self):
        r=d.run_case("overrun")
        self.assertEqual(r["fixture_ledger"]["query_spent_nano_usd"],2180000)
        self.assertEqual(r["downstream_releases"],3)
        self.assertTrue(r["fixture_ledger"]["scope_stopped"])

    def test_invalid_schema_still_settled(self):
        r=d.run_case("schema_rejection")
        self.assertEqual(r["fixture_ledger"]["settled_calls"],4)
        self.assertEqual(r["downstream_releases"],3)

    def test_fixed_query_policy_rejects_valid_but_different_selection(self):
        r=d.run_case("different_query")
        self.assertEqual(r["reason"],"fixed_query_policy")
        self.assertEqual(r["fixture_ledger"]["settled_calls"],4)
        self.assertEqual(r["mcp_fixture_calls"],3)

    def test_denial_zero_wire(self):
        r=d.run_case("preflight_denied")
        self.assertEqual(r["post_fixture_calls"],0)
        self.assertEqual(r["get_fixture_calls"],0)
        self.assertEqual(r["mcp_fixture_calls"],0)

    def test_full_demo_never_network(self):
        with patch("http.client.HTTPSConnection",side_effect=AssertionError("network forbidden")):
            result=d.demo()
        self.assertEqual((result["scenarios"],result["matched"]),(18,18))
        self.assertFalse(result["real_ledger_used"])
        self.assertFalse(result["live_ready"])
