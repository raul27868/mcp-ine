"""D.3.22: virtual waiting + real-shaped ninth journal, fictional I/O only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend.llm.agent_transport import HTTPStatus
from backend.llm.openrouter import ProviderError
from experiments import agent_generation_wait as wait
from experiments import agent_ninth_query as ninth
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_first_query as first
from experiments import agent_metadata_sync as sync
from experiments import agent_wire_integration as integration
from backend.security.budget import BudgetDenied
import test_agent_ninth_query as baseline


class PolicyTests(unittest.TestCase):
    def test_demo(self):
        r=wait.demo()
        self.assertEqual(r["matched"],r["scenarios"])
        self.assertEqual(r["network_calls"],0)
        for case in r["results"]:
            self.assertLessEqual(case["fixture_gets"],7)

    def test_only_404_retry(self):
        for status in (302,400,401,403,429,500,503):
            with self.subTest(status=status):
                r=[]
                def exchange(*_): raise HTTPStatus(status)
                with self.assertRaises(HTTPStatus):
                    wait.poll("gen-fixture",exchange=exchange,clock=lambda:0,
                              remaining_scope=lambda:180,pause=self.fail,trace=r)
                self.assertEqual(len(r),1)

    def test_invalid_id(self):
        with self.assertRaises(ProviderError):
            wait.poll("bad/id",exchange=self.fail,clock=lambda:0,
                      remaining_scope=lambda:180,pause=self.fail,trace=[])

    def test_no_second_sequence(self):
        with self.assertRaises(ProviderError):
            wait.poll("gen-fixture",exchange=self.fail,clock=lambda:0,
                      remaining_scope=lambda:180,pause=self.fail,trace=[{}])

    def test_late_200_discarded(self):
        clock=wait.Clock()
        def exchange(*_):
            clock.advance(16)
            return {}
        with self.assertRaisesRegex(ProviderError,"lookup_window_expired"):
            wait.poll("gen-fixture",exchange=exchange,clock=clock,
                      remaining_scope=lambda:45-clock(),pause=clock.advance,trace=[])

    def test_short_scope_no_get(self):
        with self.assertRaisesRegex(ProviderError,"lookup_window_insufficient"):
            wait.poll("gen-fixture",exchange=self.fail,clock=lambda:0,
                      remaining_scope=lambda:44,pause=self.fail,trace=[])

    def test_clock_regression(self):
        times=iter([10,9])
        with self.assertRaisesRegex(ProviderError,"lookup_clock_invalid"):
            wait.poll("gen-fixture",exchange=self.fail,clock=lambda:next(times),
                      remaining_scope=lambda:180,pause=self.fail,trace=[])

    def test_nonfinite_deadline(self):
        with self.assertRaisesRegex(ProviderError,"lookup_clock_invalid"):
            wait.poll("gen-fixture",exchange=self.fail,clock=lambda:0,
                      remaining_scope=lambda:float('nan'),pause=self.fail,trace=[])

    def test_protocol_error_not_retried(self):
        trace=[]
        def exchange(*_): raise ProviderError("protocol_failure")
        with self.assertRaisesRegex(ProviderError,"protocol_failure"):
            wait.poll("gen-fixture",exchange=exchange,clock=lambda:0,
                      remaining_scope=lambda:180,pause=self.fail,trace=trace)
        self.assertEqual(len(trace),1)

    def test_response_shape(self):
        with self.assertRaisesRegex(ProviderError,"lookup_shape"):
            wait.poll("gen-fixture",exchange=lambda *_:[],clock=lambda:0,
                      remaining_scope=lambda:180,pause=self.fail,trace=[])


class IntegratedTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(prefix="ine-eighth-draft-generation-wait-")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        baseline.fixture(self.root)

    def migrate(self): return ninth.migrate(self.root,ninth.MIGRATE)

    def exercise(self, ready, *, mismatch=False, scope=170):
        protocols=[]
        class FixtureHTTP(adapted.AdaptedHTTP):
            def __init__(self, **kwargs):
                assert type(kwargs["factory"]) is integration.ScriptedWire
                assert kwargs["key"] == "fixture-not-a-key"
                super().__init__(**kwargs)
                self.virtual=wait.Clock()
                self.poll_trace=[]
                protocols.append(self)

            def generation(self):
                assert self.attempted and self.identifier
                def exchange(identifier,timeout):
                    assert identifier==self.identifier and timeout==15
                    self.virtual.advance(1)
                    self.lookups+=1
                    self.factory.fault="lookup_unavailable" if self.virtual()<ready else None
                    if mismatch:
                        self.factory.generation["data"]["total_cost"]="0.000033793"
                    # No network: this uses the existing real-shaped scripted wire.
                    return self._exchange("GET","/api/v1/generation?id="+identifier)[1]
                return wait.poll(self.identifier,exchange=exchange,clock=self.virtual,
                                 remaining_scope=lambda:scope-self.virtual(),pause=self.virtual.advance,
                                 trace=self.poll_trace)
        with patch.object(adapted,"AdaptedHTTP",FixtureHTTP):
            r=baseline.NinthTests.exercise(self,"total")
        p=protocols[0]
        self.assertEqual(p.factory.methods.count("POST"),1)
        self.assertEqual(p.factory.methods.count("GET"),len(p.poll_trace))
        self.assertTrue(r["ledger"]["stopped"])
        return r,p

    def test_delayed_generation_allows_full_fixed_flow(self):
        r,p=self.exercise(61)
        self.assertGreater(p.virtual(),60)
        self.assertEqual(len(p.poll_trace),7)
        self.assertEqual(r["status"],"answered")
        self.assertEqual(r["ledger"]["local_stages_completed"],5)
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],5)
        self.assertEqual(r["ledger"]["spent_nano_usd"],598080)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],1500000)

    def test_persistent_404_then_terminal_recovery(self):
        r,p=self.exercise(1000)
        self.assertEqual(r["reason"],"wire_lookup_failed")
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        audit=ninth.audit(self.root,lambda:sync.fixture_payloads(598080)[0])
        self.assertEqual(audit["relation"],"pending_or_unverified_cost")
        observed=[]
        def lookup(identifier):
            observed.append(identifier)
            return p.factory.generation
        recovered=first._recover(self.root,lookup=lookup,lease_factory=ninth.NinthLease)
        self.assertEqual(observed,[p.identifier])
        self.assertEqual(recovered["status"],"settled_stopped")
        self.assertFalse(recovered["proposal_may_continue"])
        self.assertEqual(recovered["post_attempts"],0)
        state=ninth.inspect(self.root)
        self.assertEqual(state["spent_nano_usd"],598080)
        self.assertEqual(state["reserved_nano_usd"],1500000)
        self.assertEqual(state["mcp_attempt_markers"],0)
        self.assertEqual(ninth.audit(self.root,lambda:sync.fixture_payloads(598080)[0])["relation"],"exact_confirmed_total")
        with self.assertRaises(BudgetDenied): ninth.NinthLease(self.root,baseline.permission())

    def test_delayed_charge_mismatch_blocks(self):
        r,p=self.exercise(25,mismatch=True)
        self.assertEqual(r["status"],"abstain")
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)

    def test_scope_margin_blocks(self):
        r,p=self.exercise(25,scope=46)
        self.assertEqual(r["reason"],"wire_lookup_failed")
        self.assertEqual(r["ledger"]["reserved_nano_usd"],3000000)
        self.assertEqual(r["ledger"]["mcp_attempt_markers"],0)
        self.assertEqual(len(p.poll_trace),1)


if __name__ == "__main__": unittest.main()
