"""A.5.6A: synthetic v13 successor and one-shot candidate runner.

Only owns a temporary directory built by a synthetic checkpoint callback.
No path argument, real credential, real factory, activation or recovery API.
The existing v12 chain is never modified; the successor shares its lock.
"""
from contextlib import closing
from dataclasses import dataclass
from datetime import timedelta
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from backend.agent.contracts import ContractError
from backend.llm.openrouter import ProviderError, key_summary
from backend.llm.metadata_policy import NULLABLE_NONREQUESTED
from backend.security.budget import Budget, BudgetDenied
from backend.security.pricing import dollars, NANO
from experiments import agent_real_evaluation_plan as plan
from experiments import agent_semantic_candidate_wire as wire
from experiments import agent_semantic_sequence as seq
from experiments import agent_metadata_sync as sync
from experiments import agent_metadata_adaptation as adapted
from experiments import agent_wire_integration as integration
from experiments.agent_benchmark_fixtures import model_proposals

VERSION = "0.1.0"
SCHEMA_VERSION = 13
ORDER = wire.candidate.PILOT
HOLD = seq.HOLD
HISTORICAL = 911544
COSTS = (51360,45960,45288,48912,49344,48936)
MATCHES = (True,False,True,False,True,True)
DATABASE = "budget-semantic-v13-fixture.sqlite"
SERIES_TABLE = "candidate_series"
BINDINGS = "candidate_bindings"
RECEIPTS = "candidate_receipts"
ACTIVE = tuple(t for t in seq._archive("Q10") if t != seq.TRANSITION)
FIXTURE_REVISION = "0" * 40  # deliberately not a real commit or live authorization
WARNINGS = {"warning:cache_write_usage_unverified",
            *("warning:nullable_nonrequested_unverified:"+k for k in NULLABLE_NONREQUESTED)}
require = seq.require
tenth, durable, review = seq.tenth, seq.durable, seq.review


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode("ascii")).hexdigest()


def _rows(db, table):
    require(re.fullmatch(r"[a-z0-9_]+", table) is not None, "table_name")
    return db.execute("SELECT * FROM "+table+" ORDER BY rowid").fetchall()


def _tables(db):
    return [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def _schema_sql(db):
    return dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))


def _snapshot(db, suffix=""):
    return {t: _rows(db, t+suffix) for t in ACTIVE}


def _evidence(db, snapshot):
    journal = snapshot["journal"]
    require(len(journal)==1, "candidate_attempt_missing")
    call = db.execute("SELECT * FROM calls WHERE id=?",(journal[0][0],)).fetchone()
    require(call is not None, "candidate_call_missing")
    return _digest({"scope_tables":snapshot,"call":call})


def _trigger_sql(t, action):
    name = t+"_"+action.lower()+"_immutable"
    return name, f"CREATE TRIGGER {name} BEFORE {action} ON {t} BEGIN SELECT RAISE(ABORT,'historical archive immutable'); END"


def _triggers(tables):
    out = {}
    for t in tables:
        actions = (() if t in (*ACTIVE,"calls","control") else
                   ("UPDATE","DELETE") if t == RECEIPTS else ("UPDATE","DELETE","INSERT"))
        out.update(_trigger_sql(t, a) for a in actions)
    # active binding is immutable as in the original runner
    out.update(_trigger_sql(seq.BINDING, a) for a in ("UPDATE","DELETE","INSERT"))
    return out


def _drop_triggers(db):
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():
        require(re.fullmatch(r"[a-z0-9_]+", name) is not None, "trigger_name")
        db.execute("DROP TRIGGER "+name)


def _install_triggers(db):
    for sql in _triggers(_tables(db)).values():
        db.execute(sql)


def _new_scope(db, schema, binding):
    durable.accounting.initialize_journal(db)
    db.execute(tenth.OBS_SCHEMA)
    for sql in tenth.LOCAL_SCHEMAS.values():
        db.execute(sql)
    db.execute(schema)
    nonce = uuid4().hex
    db.execute("INSERT INTO query_scope VALUES(1,?,'fresh',1,NULL,NULL,NULL,'candidate-labels')", (nonce,))
    db.execute(seq.live.BINDING_SCHEMA)
    db.execute("INSERT INTO semantic_case_binding VALUES(?,?,?)", binding)


def _archive(db, suffix, tables):
    for t in tables:
        db.execute("ALTER TABLE "+t+" RENAME TO "+t+suffix)


def _budget(path):
    b = object.__new__(Budget)
    b.path = path
    return b


def _fingerprints(root):
    # Only the original files created by the owned fixture, never a VPS path.
    result = {}
    for path in sorted(root.iterdir()):
        if path.name == DATABASE:
            continue
        durable._check_file(path)
        require(not path.name.endswith(("-wal","-shm","-journal")), "source_sidecar")
        result[path.name] = review._fingerprint(path)[-1].hex() if path.name.endswith(".sqlite") else wire.sha(path.read_bytes())
    return result


@dataclass(frozen=True)
class FixturePermit:
    binding: tuple
    scope_nonce: str
    observed_at: object
    expires_at: object
    deadline: float


class _Lease(seq.Lease):
    """Reuse the original accounting, metadata ticket and dispatch guard."""
    schema_version = SCHEMA_VERSION

    @staticmethod
    def _paths(root):
        require(root != seq.PRIVATE and root.name.startswith("ine-eighth-draft-"),
                "synthetic_root_required")
        return root, root/DATABASE, root/seq.gate.LOCK

    def __init__(self, owner, permit):
        state, nonce, binding = owner._inspect()
        require(type(permit) is FixturePermit and permit is owner._issued
                and permit.binding == owner._full_binding(binding)
                and permit.scope_nonce == nonce and tenth.time_left(permit)>0
                and state["scope_state"]=="fresh" and state["query_reserved_nano_usd"]==0,
                "fixture_permission_required")
        self.binding, self.baseline = binding, state["spent_nano_usd"]
        self.permit, self.stage_deadline, self.stage_quote_at = permit, None, None
        self.stage_ticket = None
        # The base constructor opens the same lock as v12 and verifies the nonce.
        adapted.AdaptedLease.__init__(self,owner.root,nonce,grant=True,accept_residual=True)
        try:
            self.owner = owner
            owner._check_lock(self.fd)
        except BaseException:
            self.close("authority_changed")
            raise

    def dispatch(self,rid,body,send):
        self.owner._check_lock(self.fd)
        protocol=getattr(send,"__self__",None)
        require(type(protocol) is tenth.DeferredHTTP and protocol.lease is self
                and type(protocol.factory) is integration.ScriptedWire
                and protocol.key=="fixture-not-a-key" and protocol.digest==self.binding[2]
                and getattr(send,"__func__",None) is tenth.DeferredHTTP.post_once,
                "fixture_transport_required")
        def checked(raw):
            self.owner._check_lock(self.fd)
            return send(raw)
        return super().dispatch(rid,body,checked)

    def record_completion(self,rid,completion,**kwargs):
        with self.mutex:
            self._owned()
            gen = completion.get("id") if type(completion) is dict else None
            if type(gen) is str:
                with self.budget.transaction() as db:
                    for t in _tables(db):
                        if t.startswith("journal_"):
                            require(not db.execute("SELECT 1 FROM "+t+" WHERE gen=?",(gen,)).fetchone(),
                                    "historical_generation_replayed")
            # All historical journal tables (including candidate cases) checked above.
            return adapted.AdaptedLease.record_completion(self,rid,completion,**kwargs)


def _confirmed(db, snapshot, baseline, binding, verdict):
    """Strictly distinguish a proposal-only failure from usage/identity failure."""
    scope = snapshot["query_scope"]
    require(len(scope)==1 and scope[0][2:4]==("closed",1)
            and snapshot[seq.BINDING]==[binding]
            and not any(snapshot[t] for t in tenth.LOCAL_TABLES), "scope_not_closed")
    journal = snapshot["journal"]
    obs = snapshot[tenth.OBS_TABLE]
    require(len(journal)==len(obs)==1, "attempt_or_observation_missing")
    j = journal[0]
    # Explicit columns from initialize_journal; no raw proposal is stored.
    rid,stage,digest,state,ib,ob,_,qt,attempt,completed,gen,anchor,_,_,identity,semantic,prompt,output,issues,settled = j
    require(stage=="interpret" and digest==binding[2] and (ib,ob)==(16000,1500)
            and attempt and completed and settled and identity==1
            and type(prompt) is int and 0<prompt<=16000
            and type(output) is int and 0<output<=1500, "unconfirmed_candidate")
    tenth.generation_id(gen)
    call = db.execute("SELECT reserved,actual FROM calls WHERE id=?",(rid,)).fetchone()
    require(call is not None and call[0]==HOLD and type(call[1]) is int and 0<=call[1]<=HOLD
            and anchor is not None and Fraction(anchor)*NANO==call[1],"candidate_cost_not_exact")
    observed = obs[0]
    require(observed[:4]==("interpret",baseline,baseline,0) and observed[4]>=tenth.deferred.CAP+HOLD
            and observed[5:]==(digest,qt),"candidate_observation_changed")
    parsed = json.loads(issues)
    require(type(parsed) is list and all(type(x) is str for x in parsed),"candidate_issues")
    require(verdict["evaluable"] is True and type(verdict["semantic_match"]) is bool
            and type(verdict["contract_valid"]) is bool
            and semantic==int(verdict["semantic_match"]),"candidate_verdict_not_evaluable")
    if semantic==1:
        require(state=="settled" and verdict["contract_valid"] and verdict["reason"] is None
                and all(x in WARNINGS for x in parsed),"candidate_success_not_exact")
    else:
        require(state=="settled_stopped" and type(verdict["reason"]) is str
                and parsed.count("invalid_proposal_or_usage")==1
                and all(x in WARNINGS or x=="invalid_proposal_or_usage" for x in parsed),
                "candidate_failure_not_only_semantic")
    return rid,call[1]


class SyntheticSuccessor:
    """One disposable series. The supplied builder must create synthetic v12 in
    the newly owned empty directory; never accepts a ledger path or transport.
    """
    def __init__(self, fixture_builder):
        self.temp = TemporaryDirectory(prefix="ine-eighth-draft-")
        self.root = Path(self.temp.name)
        self.path = self.root/DATABASE
        self._issued = None
        try:
            fixture_builder(self.root)
            with seq.live._lock(self.root):
                state,_,_,rows,base,_ = seq._inspect(self.root)
                require(state["schema_version"]==12 and state["case"]=="Q10"
                        and state["next_case"] is None and state["spent_nano_usd"]==HISTORICAL
                        and state["reserved_nano_usd"]==HOLD and state["query_reserved_nano_usd"]==0
                        and tuple(r["query_spent_nano_usd"] for r in state["case_results"])==COSTS
                        and tuple(r["journal_semantic_accepted"] for r in state["case_results"])==MATCHES,
                        "terminal_v12_required")
                with closing(seq._read(self.root/seq.gate.DATABASE)) as db:
                    seq._confirmed(db,state,base)
                require(seq._audit_locked(self.root,lambda:sync.fixture_payloads(HISTORICAL)[0],
                                          state,base)["final_aggregate_matches_confirmed"],
                        "synthetic_v12_audit_required")
                lock_stat=(self.root/seq.gate.LOCK).lstat()
                self.lock_identity=(lock_stat.st_dev,lock_stat.st_ino)
                self.history = rows
                self.sources = _fingerprints(self.root)
                self.ancestry = _digest(self.sources)
                manifest,self.manifest_hash = wire.verify_manifest()
                self.bindings = [(r["case"],r["candidate_packet_sha256"],r["candidate_wire_sha256"])
                                 for r in manifest["cases"]]
                self.header = (wire.SERIES, FIXTURE_REVISION, wire.candidate.VERSION,
                               wire.candidate.diag.VERSION, self.manifest_hash, self.ancestry)
                # O_EXCL: no second successor for this source. Archive on copy only.
                fd = os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,"wb") as dst, open(self.root/seq.gate.DATABASE,"rb") as src:
                    shutil.copyfileobj(src,dst)
                    dst.flush()
                    os.fsync(dst.fileno())
                require(wire.sha(self.path.read_bytes())==self.sources[seq.gate.DATABASE],
                        "successor_copy_mismatch")
                with _budget(self.path).transaction() as db:
                    schema = db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
                    _drop_triggers(db)
                    _archive(db,"_q10",seq._archive("Q10"))
                    db.execute("CREATE TABLE candidate_series(series TEXT, revision TEXT, prompt TEXT, diagnostic TEXT, manifest TEXT, ancestry TEXT)")
                    db.execute("INSERT INTO candidate_series VALUES(?,?,?,?,?,?)",self.header)
                    db.execute("CREATE TABLE candidate_bindings(case_id TEXT PRIMARY KEY, packet_hash TEXT, wire_hash TEXT)")
                    db.executemany("INSERT INTO candidate_bindings VALUES(?,?,?)",self.bindings)
                    db.execute("CREATE TABLE candidate_receipts(case_id TEXT PRIMARY KEY, spent INTEGER, evidence TEXT, verdict TEXT)")
                    _new_scope(db,schema,self.bindings[0])
                    _install_triggers(db)
                    db.execute("PRAGMA user_version=13")
                    durable._integrity(db)
                    self._schema_sql=_schema_sql(db)
                self._inspect()
        except BaseException:
            self.temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.temp.cleanup()

    def _check_lock(self,fd=None):
        require(self.root==Path(self.temp.name) and self.path==self.root/DATABASE,"owned_fixture_required")
        path=self.root/seq.gate.LOCK
        durable._check_file(path)
        info=path.lstat()
        require((info.st_dev,info.st_ino)==self.lock_identity,"shared_lock_replaced")
        if fd is not None:
            owned=os.fstat(fd)
            require((owned.st_dev,owned.st_ino)==self.lock_identity,"shared_lock_replaced")

    def _full_binding(self,binding):
        return (*self.header,*binding)

    def _inspect(self):
        self._check_lock()
        require(_fingerprints(self.root)==self.sources,"v12_chain_changed")
        require(wire.sha(wire.MANIFEST.read_bytes())==self.manifest_hash,"wire_manifest_changed")
        review._no_sidecars(self.path)
        durable._check_file(self.path)
        with closing(seq._read(self.path)) as db:
            db.execute("PRAGMA query_only=ON")
            tables = _tables(db)
            require(_schema_sql(db)==self._schema_sql,"candidate_table_schema_changed")
            binding_rows = _rows(db,seq.BINDING)
            require(len(binding_rows)==1 and binding_rows[0] in self.bindings,"candidate_binding_changed")
            binding = binding_rows[0]
            index = self.bindings.index(binding)
            expected = (set(self.history)-set(seq._archive("Q10"))) | {t+"_q10" for t in seq._archive("Q10")} | set(ACTIVE) | {SERIES_TABLE,BINDINGS,RECEIPTS}
            for c in ORDER[:index]:
                expected.update(t+"_candidate_"+c.lower() for t in ACTIVE)
            tenth._schema(db,SCHEMA_VERSION,sorted(expected),_triggers(expected))
            require(set(tables)==expected and _rows(db,SERIES_TABLE)==[self.header]
                    and _rows(db,BINDINGS)==self.bindings,"series_binding_changed")
            for t,old in self.history.items():
                if t!="calls":
                    name=t+"_q10" if t in seq._archive("Q10") else t
                    require(seq._rows(db,name)==old,"v12_history_changed")
            calls = _rows(db,"calls")
            original_calls = {r[0]:r for r in self.history["calls"]}
            all_calls = {r[0]:r for r in calls}
            require(all(all_calls.get(k)==v for k,v in original_calls.items()),"v12_calls_changed")
            receipts = _rows(db,RECEIPTS)
            require(tuple(r[0] for r in receipts)==ORDER[:len(receipts)]
                    and index<=len(receipts)<=index+1,"candidate_receipt_order")
            expected_ids=set(original_calls)
            baseline=HISTORICAL
            for i,(case,spent,digest,verdict_json) in enumerate(receipts):
                snap=_snapshot(db,"_candidate_"+case.lower() if i<index else "")
                require(_evidence(db,snap)==digest,"candidate_archive_changed")
                rid,cost=_confirmed(db,snap,baseline,self.bindings[i],json.loads(verdict_json))
                baseline+=cost
                require(spent==baseline and rid not in expected_ids,"candidate_receipt_cost")
                expected_ids.add(rid)
            scope=_rows(db,"query_scope")
            require(len(scope)==1 and scope[0][2] in ("fresh","closed") and scope[0][3]==1,
                    "candidate_not_stopped")
            current=_snapshot(db)
            journal=current["journal"]
            require(len(journal)<=1 and not any(current[t] for t in tenth.LOCAL_TABLES)
                    and (scope[0][2]!="fresh" or (not journal and not current[tenth.OBS_TABLE]
                                                 and len(receipts)==index)), "candidate_scope_invalid")
            require(not journal or journal[0][2]==binding[2],"candidate_journal_binding")
            if journal:
                expected_ids.add(journal[0][0])
            require(set(all_calls)==expected_ids,"unexpected_candidate_calls")
            spent,reserved=db.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
            require(spent>=baseline and reserved in (HOLD,2*HOLD),"candidate_totals_changed")
            done=len(receipts)==index+1
            state=dict(schema_version=SCHEMA_VERSION,case=binding[0],scope_state=scope[0][2],
                       scope_stopped=True,stopped=True,spent_nano_usd=spent,
                       reserved_nano_usd=reserved,historical_hold_nano_usd=HOLD,
                       query_reserved_nano_usd=reserved-HOLD,post_markers=sum(j[8] is not None for j in journal),
                       mcp_attempt_markers=0,audited_cases=[r[0] for r in receipts],
                       next_case=ORDER[index+1] if done and index+1<len(ORDER) else None,
                       complete=done and index==len(ORDER)-1)
            return state,scope[0][1],binding

    def inspect(self):
        with seq.live._lock(self.root):
            return self._inspect()[0]

    def permit(self, case):
        with seq.live._lock(self.root):
            state,nonce,binding=self._inspect()
            require(case==binding[0] and state["scope_state"]=="fresh","fixture_case_not_fresh")
            require(self._issued is None,"fixture_permission_already_issued")
            now=tenth.first.utc()
            self._issued=FixturePermit(self._full_binding(binding),nonce,now,now+timedelta(seconds=180),monotonic()+180)
            return self._issued

    def prepare(self, case):
        with seq.live._lock(self.root):
            state,_,binding=self._inspect()
            require(state["next_case"]==case and case in ORDER and state["query_reserved_nano_usd"]==0,
                    "candidate_next_case_not_audited")
            with _budget(self.path).transaction() as db:
                schema=db.execute("SELECT sql FROM sqlite_master WHERE name='query_scope'").fetchone()[0]
                _drop_triggers(db)
                _archive(db,"_candidate_"+binding[0].lower(),ACTIVE)
                _new_scope(db,schema,self.bindings[ORDER.index(case)])
                _install_triggers(db)
                self._schema_sql=_schema_sql(db)
            self._issued=None
            return self._inspect()[0]

    def run(self, permit, *, fault=None, proposal=None, generation=None, metadata=None,
            audit_delta=0):
        """One synthetic POST; no injected transport or actual key/GET."""
        require(type(permit) is FixturePermit and permit is self._issued
                and type(audit_delta) is int,"fixture_permission_required")
        case=permit.binding[-3]
        binding,body=wire.request(case)
        require(permit.binding==self._full_binding(binding),"fixture_binding_changed")
        require(fault is None or fault in (*seq.runner.FAULTS,"cost_overrun","invalid_usage"),"unknown_fixture_fault")
        if proposal is None:
            proposal=model_proposals()["Q04" if fault=="semantic_mismatch" and case!="Q04"
                                     else "Q01" if fault=="semantic_mismatch" else case]
        msg=json.dumps({"role":"assistant","content":json.dumps(proposal),"tool_calls":[]})
        completion,gen=adapted.responses("interpret",msg,fault or "observed_shape")
        completion["id"]=gen["data"]["id"]=generation or "gen-fixture-candidate-"+case.lower()
        if fault=="cost_overrun":
            completion["usage"]["cost"]=gen["data"]["total_cost"]="0.001500001"
        if fault=="invalid_usage":
            completion["usage"]["total_tokens"]+=1
        fake=integration.ScriptedWire(completion,gen,fault)
        result=dict(evaluable=False,semantic_match=False,contract_valid=False,reason="metadata_or_window_denied")
        diagnostic=wire.candidate.diag.not_applicable()
        trace=[]
        with _Lease(self,permit) as lease:
            try:
                stamp=tenth.first.utc()
                start=monotonic()
                payloads=sync.fixture_payloads(lease.baseline)
                if metadata is not None:
                    # Only in-memory fixture payload replacement; no callback.
                    payloads=metadata
                assessment,quote=lease.observe("interpret",payloads,stamp,binding[2])
                left=min(tenth.time_left(permit),60-(monotonic()-start),
                         60-(tenth.first.utc()-stamp).total_seconds())
                require(quote is not None and left>=tenth.timing.ADMISSION_SECONDS,"fixture_metadata_denied")
                lease.stage_deadline=monotonic()+left
                lease.stage_quote_at=stamp
                protocol=tenth.DeferredHTTP(lease=lease,permit=permit,trace=trace,factory=fake,
                    key="fixture-not-a-key",deadline=lease.stage_deadline,digest=binding[2],pause=lambda _:None)
                rid,reserved=durable.accounting.reserve(lease,"interpret",quote=quote,input_bound=16000,
                                                       output_bound=1500,request_hash=binding[2])
                require(reserved==HOLD,"unexpected_reservation")
                received,parsed=lease.dispatch(rid,body,protocol.post_once)
                anchor=lease.record_completion(rid,parsed,semantic_valid=None)
                try:
                    verdict=wire.evaluate(case,received)
                    result=dict(evaluable=anchor["semantic_pending"],semantic_match=verdict["semantic_match"],
                                contract_valid=verdict["contract_valid"],reason=verdict["reason"])
                    diagnostic=verdict["contract_diagnostic"]
                except ContractError:
                    result["reason"]="structured_channel_invalid"
                if anchor["semantic_pending"]:
                    lease.record_semantic(rid,result["semantic_match"])
                try:
                    data=protocol.generation()
                except ProviderError:
                    lease.uncertain(rid,"lookup_unavailable")
                else:
                    lease.settle(rid,data)
            except (BudgetDenied,ProviderError,OSError,ValueError,TypeError,KeyError,sqlite3.Error):
                result["reason"]="wire_or_budget_blocked"
                result["evaluable"]=False
        audited=False
        with seq.live._lock(self.root):
            state,_,current=self._inspect()
            require(current==binding and state["scope_state"]=="closed","candidate_scope_not_closed")
            # Synthetic terminal GET observation ONLY; exact usage + exact economic journal.
            usage=state["spent_nano_usd"]+audit_delta
            try:
                key=key_summary(sync.fixture_payloads(usage)[0])
                observed=dollars(key["usage_usd"])*NANO
                require(key["is_management_key"] is False and key["is_provisioning_key"] is False
                        and key["limit_reset"] is None and 0<dollars(key["limit_usd"])<=2
                        and observed==state["spent_nano_usd"] and state["query_reserved_nano_usd"]==0,
                        "candidate_audit_not_exact")
                with _budget(self.path).transaction() as db:
                    snap=_snapshot(db)
                    _,cost=_confirmed(db,snap,lease.baseline,binding,result)
                    require(state["spent_nano_usd"]==lease.baseline+cost,"candidate_cost_total")
                    db.execute("INSERT INTO candidate_receipts VALUES(?,?,?,?)",
                               (case,int(observed),_evidence(db,snap),json.dumps(result,sort_keys=True)))
                audited=True
            except (BudgetDenied,ValueError,TypeError,KeyError,sqlite3.Error,ZeroDivisionError,ProviderError):
                pass
            state=self._inspect()[0]
        return dict(version=VERSION,mode="synthetic-candidate-successor",series=wire.SERIES,case=case,
                    packet_sha256=binding[1],request_sha256=binding[2],manifest_sha256=self.manifest_hash,
                    aggregate_delta_nano_usd=audit_delta,
                    **result,contract_diagnostic=diagnostic,aggregate_audited=audited,
                    status=("matched_stopped" if result["semantic_match"] else "semantic_failed_stopped")
                           if audited else "blocked",
                    fixture_post_attempts=fake.methods.count("POST"),fixture_get_attempts=fake.methods.count("GET"),
                    fixture_connections_closed=fake.closed==len(fake.methods),
                    plan_released=False,proposal_retained=False,fixture_ledger=state,
                    **plan.stopped_fields())
