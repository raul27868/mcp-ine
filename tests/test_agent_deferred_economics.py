"""Offline-only checks for the delayed aggregate policy."""
import asyncio
import unittest

from backend.security.budget import BudgetDenied
from experiments import agent_deferred_economics as d
from experiments import agent_metadata_sync as sync
from experiments import agent_timing_rehearsal as timing


class DeferredPolicyTests(unittest.TestCase):
    def evaluate(self, observed, costs=(), previous=d.BASELINE, modify=None):
        p=sync.fixture_payloads(observed)
        if modify:
            modify(p)
        return d.assess(p,d.BASELINE,costs,previous)

    def test_initial_exact(self):
        r=self.evaluate(d.BASELINE)
        self.assertTrue(r["accepted"])
        self.assertTrue(r["aggregate_exact"])
        self.assertEqual(r["unreflected_confirmed_cost_nano_usd"],0)

    def test_initial_old_history_denied(self):
        self.assertFalse(self.evaluate(216480)["accepted"])

    def test_lag_is_exact_confirmed_suffix(self):
        a,b,c=1,23,456
        r=self.evaluate(d.BASELINE+a,(a,b,c))
        self.assertEqual(r["status"],"confirmed_lag")
        self.assertEqual(r["unreflected_confirmed_cost_nano_usd"],b+c)
        self.assertEqual(r["conservative_key_remaining_nano_usd"],2_000_000_000-d.BASELINE-a-b-c)

    def test_nonprefix_denied_even_within_confirmed_range(self):
        r=self.evaluate(d.BASELINE+2,(1,23,456))
        self.assertIn("usage_not_confirmed_prefix",r["failed_checks"])

    def test_aggregate_must_not_regress(self):
        r=self.evaluate(d.BASELINE,(1,23),d.BASELINE+1)
        self.assertIn("usage_regressed",r["failed_checks"])

    def test_zero_cost_checkpoint(self):
        r=self.evaluate(d.BASELINE,(0,0))
        self.assertTrue(r["aggregate_exact"])

    def test_subnano_denied(self):
        r=self.evaluate(d.BASELINE,(1,),modify=lambda p:p[0]["data"].update(usage="0.0002416081"))
        self.assertIn("invalid_metadata",r["failed_checks"])

    def test_insufficient_conservative_credit(self):
        r=self.evaluate(d.BASELINE,(1,),modify=lambda p:p[0]["data"].update(limit_remaining=d.decimal_nano(d.CAP+d.HOLD)))
        self.assertIn("credit_after_lag_and_hold",r["failed_checks"])

    def test_exact_credit_boundary(self):
        r=self.evaluate(d.BASELINE,(1,),modify=lambda p:p[0]["data"].update(limit_remaining=d.decimal_nano(d.CAP+d.HOLD+1)))
        self.assertTrue(r["accepted"])

    def test_invalid_prior_observation(self):
        with self.assertRaises(BudgetDenied):
            self.evaluate(d.BASELINE,(1,),d.BASELINE+2)

    def test_negative_cost(self):
        with self.assertRaises(BudgetDenied):
            self.evaluate(d.BASELINE,(-1,))

    def test_boolean_cost(self):
        with self.assertRaises(BudgetDenied):
            self.evaluate(d.BASELINE,(True,))

    def test_excess_cost(self):
        with self.assertRaises(BudgetDenied):
            self.evaluate(d.BASELINE,(d.CAP+1,))

    def test_seventh_stage_denied(self):
        with self.assertRaises(BudgetDenied):
            self.evaluate(d.BASELINE,(0,)*6)

    def test_observation_cannot_create_fake_prior_stage(self):
        with d.Fixture(timing.Clock(),"exact") as f, f.lease(grant=True) as lease:
            with self.assertRaises(BudgetDenied):
                lease.observe("operations",sync.fixture_payloads(d.BASELINE))

    def test_observation_cannot_be_replayed(self):
        with d.Fixture(timing.Clock(),"exact") as f, f.lease(grant=True) as lease:
            lease.observe("interpret",sync.fixture_payloads(d.BASELINE))
            with self.assertRaises(BudgetDenied):
                lease.observe("interpret",sync.fixture_payloads(d.BASELINE))

    def test_closed_lease_cannot_observe(self):
        with d.Fixture(timing.Clock(),"exact") as f:
            with f.lease() as lease:
                with self.assertRaises(BudgetDenied):
                    lease.observe("interpret",sync.fixture_payloads(d.BASELINE))


def scenario(case):
    def test(self):
        r=asyncio.run(d.run(case))
        self.assertTrue(d.matched(r),r)
        self.assertFalse(r["final_aggregate_checked"])
        self.assertTrue(r["next_scope_requires_exact_usage"])
        if case=="persistent_lag":
            self.assertEqual(r["final_confirmed_cost_minus_last_observation_nano_usd"],6*d.COST)
            self.assertEqual([x["assessment"]["unreflected_confirmed_cost_nano_usd"]
                              for x in r["refresh_trace"]],[i*d.COST for i in range(6)])
        if case=="partial_progress":
            self.assertEqual(r["last_accepted_pre_stage_usage_nano_usd"],d.BASELINE+3*d.COST)
    return test


class DeferredIntegratedTests(unittest.TestCase):
    pass


for case in d.CASES:
    setattr(DeferredIntegratedTests,"test_"+case,scenario(case))
