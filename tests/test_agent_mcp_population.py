"""Shape-conforming synthetic records: no official IDs or actual INE values."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from experiments import agent_mcp_population as app


def records():
    op, tab = "81001","82001"
    tv = ["85001:84001","85002:84002","85003:84003"]
    source = {"operation":{"id":op,"name":app.OP_NAME},
              "table":{"id":tab,"name":app.TABLE_NAME,"url":"https://www.ine.es/jaxiT3/Tabla.htm?t="+tab},
              "applied_filters":tv,"period":"date="+app.DATE}
    gs = [{"Id":83001+i,"Nombre":name} for i,name in enumerate(app.GROUP_CHOICES)]
    labels = [x[0] for x in app.GROUP_CHOICES.values()]
    data = [
        {"operations":[{"Id":int(op),"Nombre":app.OP_NAME,"Codigo":"ECP"}],"truncated":False,"matches":1},
        {"results_by_operation":[{"operation_id":op,"tables":[{"Id":int(tab),"Nombre":app.TABLE_NAME,"Codigo":"CCAA_SDET"}],"truncated":False,"matches":1}]},
        {"results_by_table":[{"table_id":tab,"selected_variables":gs,"truncated":False,"total_variables":3}]},
        {"results":[{"table_id":tab,"group_id":str(g["Id"]),"selected_values":[{"Id":84001+i,"FK_Variable":85001+i,"Nombre":labels[i]}],"truncated":False} for i,g in enumerate(gs)]},
        {"results":[{"table_id":tab,"source":source,"applied_filters":tv,"applied_period":"date="+app.DATE,
                     "results":[{"Unidad":{"Nombre":"Personas"},"Escala":{"Factor":"1E0"},
                         "MetaData":[{"Id":84001+i,"Variable":{"Id":85001+i,"Nombre":"Dimensión sintética"},"Nombre":name} for i,name in enumerate(labels)]
                         +[{"Id":84004,"Variable":{"Id":85004,"Nombre":"Conceptos demógraficos"},"Nombre":"Población"},
                           {"Id":84005,"Variable":{"Id":85005,"Nombre":"Tipo de dato"},"Nombre":"Número"}],
                         "Data":[{"Fecha":"2025-01-01T00:00:00.000+01:00","Anyo":2025,
                                  "Periodo":{"Codigo":"I","Nombre":"1 de enero de"},
                                  "TipoDato":{"Codigo":"D","Nombre":"Definitivo"},"Valor":1234.0}]}]}]}
    ]
    return deepcopy(data)


class FlowTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, data, divergent=False):
        calls = []
        async def call(tool, args):
            index = len(calls)
            calls.append((tool,args))
            payload = data[index]
            return {"tool":tool,"status":"ok","isError":False,"result":{
                "structuredContent":{"result":json.dumps(payload)},
                "content":[{"type":"text","text":json.dumps({} if divergent else payload)}]}}
        report = app.new_report()
        await app.flow(call,report)
        self.assertTrue(report["context_closed"])
        return report,calls

    async def test_success_and_dynamic_ids(self):
        report,calls=await self.exercise(records())
        self.assertEqual(report["status"],"answered")
        self.assertEqual(report["evidence"]["value"],1234)
        self.assertEqual([x[0] for x in calls],list(app.REQUIRED))
        self.assertEqual(calls[-1][1]["params"]["requests"],[{"table_id":"82001","tv":["85001:84001","85002:84002","85003:84003"],"date":app.DATE}])
        self.assertEqual(report["real_llm_calls"],0)

    async def test_partial(self):
        data=records();data[1]["results_by_operation"][0]["truncated"]=True
        report,calls=await self.exercise(data)
        self.assertEqual(report["reason"],"PARTIAL");self.assertEqual(len(calls),2)

    async def test_ambiguous_table(self):
        data=records();group=data[1]["results_by_operation"][0];group["tables"].append(deepcopy(group["tables"][0]));group["matches"]=2
        report,calls=await self.exercise(data)
        self.assertEqual(report["reason"],"ambiguous_or_missing");self.assertEqual(len(calls),2)

    async def test_missing_group(self):
        data=records();group=data[2]["results_by_table"][0];group["selected_variables"].pop();group["total_variables"]=2
        report,calls=await self.exercise(data)
        self.assertEqual(report["reason"],"unexpected_groups");self.assertEqual(len(calls),3)

    async def test_foreign_value(self):
        data=records();data[3]["results"][0]["table_id"]="999"
        report,calls=await self.exercise(data)
        self.assertEqual(report["status"],"abstain");self.assertEqual(len(calls),4)

    async def test_divergence(self):
        report,calls=await self.exercise(records(),divergent=True)
        self.assertEqual(report["reason"],"UNEXPECTED_RESPONSE");self.assertEqual(len(calls),1)

    async def test_wrong_evidence(self):
        for key,value in [("Unidad",{"Nombre":"Miles"}),("Escala",{"Factor":"1E3"}),("MetaData",[])]:
            data=records();data[-1]["results"][0]["results"][0][key]=value
            report,calls=await self.exercise(data)
            self.assertEqual(report["status"],"abstain");self.assertIsNone(report["evidence"])

    async def test_bad_observations(self):
        for key,value in [("Fecha","2025-01-02T00:00:00+01:00"),("Valor",True),("TipoDato",{"Nombre":"Provisional","Codigo":"P"})]:
            data=records();data[-1]["results"][0]["results"][0]["Data"][0][key]=value
            report,calls=await self.exercise(data)
            self.assertEqual(report["status"],"abstain");self.assertIsNone(report["response"])

    async def test_wrong_source(self):
        data=records();data[-1]["results"][0]["source"]["table"]["url"]="https://example.invalid"
        report,calls=await self.exercise(data)
        self.assertEqual(report["reason"],"wrong_source")


class PinTests(unittest.TestCase):
    def test_version_change(self):
        with self.assertRaisesRegex(app.Stop,"version_changed"):
            app.verify_inventory({"official_commit":"other","sdk_version":app.SDK},[])

    def test_schema_change(self):
        with patch.object(app,"summarize",return_value=[{"input_sha256":"bad","output_sha256":"bad"}]*5):
            with self.assertRaisesRegex(app.Stop,"schema_changed"):
                app.verify_inventory({"official_commit":app.COMMIT,"sdk_version":app.SDK},[{}]*5)


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, *, match=True, error=False):
        from contextlib import asynccontextmanager
        from pathlib import Path
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        events=[]
        data=records()
        replies=[{"structuredContent":{"result":json.dumps(p)},"content":[{"type":"text","text":json.dumps(p)}],"isError":False} for p in data]
        if error:
            replies[2]=OSError("fixture failure")
        session=SimpleNamespace(initialize=AsyncMock(return_value={"capabilities":{"tools":{}}}),
            list_tools=AsyncMock(return_value={"tools":[{"name":n} for n in app.REQUIRED]}),
            call_tool=AsyncMock(side_effect=replies))
        @asynccontextmanager
        async def transport(params):
            events.append("process_open")
            try:
                yield None,None
            finally:
                events.append("process_closed")
        @asynccontextmanager
        async def session_type(*args):
            events.append("session_open")
            try:
                yield session
            finally:
                events.append("session_closed")
        pins=[{"input_sha256":i,"output_sha256":o} for i,o in app.DIGESTS] if match else []
        with tempfile.TemporaryDirectory() as d:
            args=SimpleNamespace(timeout=2,results_dir=Path(d),uv=Path("/fixture/uv"),mcp_dir=Path("/fixture/ine"))
            with patch.object(app.mcp_explorer,"official_commit",return_value=app.COMMIT),patch.object(app,"summarize",return_value=pins):
                result=await app.execute(args,(session_type,SimpleNamespace,transport,SimpleNamespace,app.SDK))
            self.assertTrue(result["session_closed"])
            snapshot=Path(result["snapshot"])
            self.assertEqual(snapshot.stat().st_mode & 0o777,0o600)
            raw=json.loads(snapshot.read_text())
            self.assertIsNotNone(raw["closed_at_utc"])
        self.assertEqual(events,["process_open","session_open","session_closed","process_closed"])
        return result,session.call_tool.await_count

    async def test_real_transport_shape_mocked(self):
        report,calls=await self.exercise()
        self.assertEqual(report["status"],"answered")
        self.assertTrue(report["schema_pins_matched"])
        self.assertEqual(calls,5)

    async def test_pins_stop_before_call(self):
        report,calls=await self.exercise(match=False)
        self.assertEqual(report["reason"],"schema_changed")
        self.assertEqual(calls,0)

    async def test_communication_failure_no_retry(self):
        report,calls=await self.exercise(error=True)
        self.assertEqual(report["reason"],"COMMUNICATION_ERROR")
        self.assertEqual(calls,3)
        self.assertIsNone(report["evidence"])
