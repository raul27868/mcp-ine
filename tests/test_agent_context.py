import copy
import json
import unittest
from unittest.mock import patch

from backend.agent.context import QueryContext, ContextError
from backend.agent.contracts import ContractError
from experiments.agent_contracts import fixtures, envelope
from experiments.agent_context import submit, row, to_values, value_proposal, run_demo

def begin(owner="owner",query="query"):
    context=QueryContext(owner,query)
    submit(context,fixtures()["interpret"])
    return context

def ops_ready():
    c=begin()
    ops=c.load_operations([row(None,"trace1",910001,"O1"),
                           row(None,"trace1",910002,"O2")],complete=True)
    return c,[x["ref"] for x in ops]

def choose_ops(c, refs):
    submit(c,{"selected_operations":[{"candidate_ref":r,"reason":"Motivo","table_queries":["Tema"]} for r in refs]})

def choose_tables(c, refs):
    submit(c,{"selected_tables":[{"table_ref":r,"reason":"Motivo"} for r in refs]})

class ContextTests(unittest.TestCase):
    def assert_code(self, code, fn, *args, **kw):
        with self.assertRaises(ContractError) as e:
            fn(*args,**kw)
        self.assertEqual(e.exception.code,code)

    def test_out_of_order_catalog(self):
        c=QueryContext("owner","query")
        self.assert_code("stage_not_ready",c.load_tables,[],complete=True)

    def test_no_scope_in_load_stage(self):
        c=begin()
        self.assert_code("stage_not_ready",c.scope)

    def test_terminal_intent_stops(self):
        c=QueryContext("owner","query")
        p=fixtures()["interpret"]
        p.update(intent="clarify",operation_queries=[])
        submit(c,p)
        self.assertEqual(c.stage,"clarify")
        self.assert_code("stage_not_ready",c.load_operations,[],complete=True)

    def test_scope_foreign_same_owner_query(self):
        c=QueryContext("owner","query")
        other=QueryContext("owner","query")
        message=json.dumps(envelope("interpret",fixtures()["interpret"],"tool"))
        self.assert_code("stale_or_foreign_scope",other.accept,c.scope(),message,mode="tool")

    def test_scope_replay(self):
        c=ops_ready()[0]
        scope=c.scope()
        other=ops_ready()[0]
        self.assert_code("stale_or_foreign_scope",other.accept,scope,"{}",mode="tool")

    def test_unknown_operation(self):
        c,refs=ops_ready()
        self.assert_code("unknown_or_foreign_reference",choose_ops,c,["op_99999999"])
        self.assertEqual(c.stage,"operations")
        choose_ops(c,[refs[0]])
        self.assertEqual(c.stage,"load_tables")

    def test_cross_context_operation(self):
        c,refs=ops_ready()
        other,foreign=ops_ready()
        self.assertNotEqual(refs,foreign)
        self.assert_code("unknown_or_foreign_reference",choose_ops,c,foreign)

    def test_rejected_proposal_is_atomic(self):
        c,refs=ops_ready()
        scope=c.scope()
        self.assert_code("unknown_or_foreign_reference",choose_ops,c,[refs[0],"op_99999999"])
        self.assertEqual(c.scope(),scope)
        choose_ops(c,[refs[1]])

    def test_unselected_operation_parent(self):
        c,refs=ops_ready()
        choose_ops(c,[refs[0]])
        self.assert_code("reference_not_selected",c.load_tables,[row(refs[1],"trace2",920001,"T")],complete=True)

    def test_missing_operation_coverage(self):
        c,refs=ops_ready()
        choose_ops(c,refs)
        self.assert_code("parent_coverage_missing",c.load_tables,[row(refs[0],"trace2",920001,"T")],complete=True)

    def test_table_selection_covers_ops(self):
        c,refs=ops_ready()
        choose_ops(c,refs)
        tables=c.load_tables([row(refs[0],"trace2",920001,"T1"),row(refs[1],"trace2",920002,"T2")],complete=True)
        self.assert_code("operation_coverage_missing",choose_tables,c,[tables[0]["ref"]])

    def test_no_partial_catalog(self):
        c=begin()
        self.assert_code("incomplete_catalog",c.load_operations,[row(None,"trace1",1,"O")],complete=False)
        self.assertEqual(c.stage,"load_operations")

    def test_duplicate_source_ids(self):
        c=begin()
        self.assert_code("duplicate_source",c.load_operations,[row(None,"trace1",1,"O"),row(None,"trace2","1","O")],complete=True)

    def test_untrusted_raw_id(self):
        c=begin()
        for value in (True,0,-1,"1:2","001","1;2",1.5):
            self.assert_code("invalid_source_id",c.load_operations,[row(None,"trace1",value,"O")],complete=True)

    def test_unknown_fields_in_projection(self):
        c=begin()
        r=row(None,"trace1",1,"O")
        r["record"]["url"]="https://example.invalid"
        self.assert_code("source_projection_shape",c.load_operations,[r],complete=True)

    def test_missing_value_fk(self):
        c,table,first,second,values=to_values()
        # Independent test of exact projection fields using loader path.
        c2=begin()
        op=c2.load_operations([row(None,"t1",1,"O")],complete=True)[0]["ref"]
        choose_ops(c2,[op])
        t=c2.load_tables([row(op,"t2",2,"T")],complete=True)[0]["ref"]
        choose_tables(c2,[t])
        g=c2.load_groups([row(t,"t3",3,"G")],complete=True)[0]["ref"]
        submit(c2,{"selected_groups":[{"table_ref":t,"group_ref":g,"value_queries":[],"reason":"G"}]})
        self.assert_code("source_projection_shape",c2.load_values,[row(g,"t4",4,"V")],complete=True)
        self.assertEqual(c2.stage,"load_values")
        self.assertEqual(len(c2.load_values([row(g,"t4",4,"V",5)],complete=True)),1)

    def test_deterministic_mixed_fk_group(self):
        c,t,g1,g2,v=to_values()
        submit(c,value_proposal(t,g1,g2,v))
        plan=c.filter_plan()
        self.assertEqual(plan["tables"][0]["tv"],["850001:840001","850002:840002","850003:840003"])
        self.assertFalse(plan["mcp_dispatch_allowed"])
        self.assertEqual(plan["tables"][0]["filters"][1]["trace_ref"],"trace-values-a")
        self.assertTrue(plan["period_and_statistical_validation_pending"])

    def test_wrong_group_same_table(self):
        c,t,g1,g2,v=to_values()
        self.assert_code("wrong_parent",submit,c,value_proposal(t,g1,g2,[v[2],v[1],v[2]]))
        self.assertEqual(c.stage,"values")

    def test_foreign_value(self):
        c,t,g1,g2,v=to_values()
        other,_,_,_,foreign=to_values("other","query")
        self.assert_code("unknown_or_foreign_reference",submit,c,value_proposal(t,g1,g2,[foreign[0],v[1],v[2]]))

    def test_missing_dimension(self):
        c,t,g1,g2,v=to_values()
        p=value_proposal(t,g1,g2,v)
        p["selections"][0]["selected_values"].pop()
        self.assert_code("group_coverage_missing",submit,c,p)

    def test_unknown_table_ref(self):
        c,t,g1,g2,v=to_values()
        self.assert_code("table_coverage_missing",submit,c,value_proposal("table_99999999",g1,g2,v))

    def test_filter_plan_before_selection(self):
        c,*_=to_values()
        self.assert_code("filter_plan_unavailable",c.filter_plan)

    def test_revision_and_closed_context(self):
        c,t,g1,g2,v=to_values()
        scope=c.scope()
        msg=json.dumps(envelope("values",value_proposal(t,g1,g2,v),"tool"))
        c.accept(scope,msg,mode="tool")
        self.assert_code("stage_not_ready",c.accept,scope,msg,mode="tool")
        c.close()
        self.assert_code("filter_plan_unavailable",c.filter_plan)

    def test_plan_copy(self):
        c,t,g1,g2,v=to_values()
        submit(c,value_proposal(t,g1,g2,v))
        p=c.filter_plan()
        p["tables"][0]["tv"][0]="injected"
        self.assertNotEqual(c.filter_plan()["tables"][0]["tv"][0],"injected")

    def test_candidate_projection_no_ids(self):
        c=begin()
        raw=row(None,"trace1",910001,"O")
        projected=c.load_operations([raw],complete=True)[0]
        self.assertEqual(set(projected),{"ref","parent_ref","label"})
        raw["record"]["Id"]=999
        self.assertEqual(c._records[projected["ref"]].source_id,"910001")

    def test_evidence_without_validation(self):
        c,t,g1,g2,v=to_values()
        submit(c,value_proposal(t,g1,g2,v))
        self.assert_code("evidence_not_validated",c.load_evidence,[{"table_ref":t,"trace_ref":"e1","label":"E"}],validated=False)

    def test_response_unknown_evidence(self):
        c,t,g1,g2,v=to_values()
        submit(c,value_proposal(t,g1,g2,v))
        c.load_evidence([{"table_ref":t,"trace_ref":"e1","label":"E"}],validated=True)
        c.load_calculations([],validated=True)
        self.assert_code("unknown_or_foreign_reference",submit,c,{"evidence_refs":["evidence_99999999"],
                              "calculation_refs":[],"explanation":"No verificado","limitations":[]})

    def test_calculation_requires_operands_in_response(self):
        c,t,g1,g2,v=to_values()
        submit(c,value_proposal(t,g1,g2,v))
        es=c.load_evidence([{"table_ref":t,"trace_ref":"e1","label":"E1"},
                            {"table_ref":t,"trace_ref":"e2","label":"E2"}],validated=True)
        er=[x["ref"] for x in es]
        cal=c.load_calculations([{"evidence_refs":er,"trace_ref":"c1","label":"C"}],validated=True)[0]["ref"]
        p={"evidence_refs":[er[0]],"calculation_refs":[cal],"explanation":"No renderizado","limitations":[]}
        self.assert_code("calculation_evidence_missing",submit,c,p)
        p["evidence_refs"]=er
        r=submit(c,p)
        self.assertEqual(c.stage,"response_proposal")
        self.assertFalse(r["mcp_dispatch_allowed"])

    def test_duplicate_group_ids_allowed_in_different_tables(self):
        c,refs=ops_ready()
        choose_ops(c,[refs[0]])
        tables=c.load_tables([row(refs[0],"t2",2,"T1"),row(refs[0],"t2",3,"T2")],complete=True)
        ts=[x["ref"] for x in tables]
        choose_tables(c,ts)
        groups=c.load_groups([row(t,"t3",1,"G") for t in ts],complete=True)
        self.assertNotEqual(groups[0]["ref"],groups[1]["ref"])
        self.assert_code("wrong_parent",submit,c,{"selected_groups":[{"table_ref":ts[0],
            "group_ref":groups[1]["ref"],"value_queries":[],"reason":"No"}]})

    def test_two_tables_preserve_independent_filters(self):
        c,refs=ops_ready()
        choose_ops(c,refs)
        tables=c.load_tables([row(refs[0],"t2",2,"T1"),row(refs[1],"t2",3,"T2")],complete=True)
        ts=[x["ref"] for x in tables]
        choose_tables(c,ts)
        groups=c.load_groups([row(t,"t3",1,"G") for t in ts],complete=True)
        gs=[x["ref"] for x in groups]
        submit(c,{"selected_groups":[{"table_ref":t,"group_ref":g,"value_queries":[],"reason":"G"}
                                     for t,g in zip(ts,gs)]})
        values=c.load_values([row(gs[0],"t4a",4,"V",5),row(gs[1],"t4b",4,"V",6)],complete=True)
        vs=[x["ref"] for x in values]
        p={"selections":[{"table_ref":t,"selected_values":[{"group_ref":g,"value_ref":v}],"reason":"V"}
                         for t,g,v in zip(ts,gs,vs)]}
        partial=copy.deepcopy(p)
        partial["selections"].pop()
        self.assert_code("table_coverage_missing",submit,c,partial)
        submit(c,p)
        plan=c.filter_plan()["tables"]
        self.assertEqual([(x["table_id"],x["tv"]) for x in plan],[("2",["5:4"]),("3",["6:4"])])

    def test_missing_group_selection(self):
        c,refs=ops_ready()
        choose_ops(c,[refs[0]])
        t=c.load_tables([row(refs[0],"t2",2,"T")],complete=True)[0]["ref"]
        choose_tables(c,[t])
        groups=c.load_groups([row(t,"t3",1,"G1"),row(t,"t3",2,"G2")],complete=True)
        self.assert_code("group_coverage_missing",submit,c,{"selected_groups":[{"table_ref":t,
            "group_ref":groups[0]["ref"],"value_queries":[],"reason":"Incompleto"}]})

    def test_value_id_same_group_different_fk(self):
        c=begin()
        op=c.load_operations([row(None,"t1",1,"O")],complete=True)[0]["ref"]
        choose_ops(c,[op])
        t=c.load_tables([row(op,"t2",2,"T")],complete=True)[0]["ref"]
        choose_tables(c,[t])
        g=c.load_groups([row(t,"t3",3,"G")],complete=True)[0]["ref"]
        submit(c,{"selected_groups":[{"table_ref":t,"group_ref":g,"value_queries":[],"reason":"G"}]})
        values=c.load_values([row(g,"t4",4,"V",5),row(g,"t4",4,"V",6)],complete=True)
        submit(c,{"selections":[{"table_ref":t,"selected_values":[{"group_ref":g,"value_ref":v["ref"]} for v in values],"reason":"V"}]})
        self.assertEqual(c.filter_plan()["tables"][0]["tv"],["5:4","6:4"])

    def test_demo_no_io(self):
        with patch("socket.create_connection",side_effect=AssertionError), \
             patch("http.client.HTTPSConnection",side_effect=AssertionError), \
             patch("sqlite3.connect",side_effect=AssertionError):
            result=run_demo()
        self.assertEqual(len(result["rejected"]),3)
        self.assertFalse(result["response_rendered"])
        self.assertFalse(result["ledger_used"])
