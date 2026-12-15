"""Offline session console. No keys, provider metadata, HTTP or real ledger."""
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from uuid import uuid4
from backend.config import private_directory
from backend.security.budget import Budget, BudgetDenied
from backend.security.limits import MAX_QUESTION_CHARS
from backend.security.preflight import dry_run
from experiments.openrouter_simulator import (
    SCENARIOS, INPUT_BOUND, OUTPUT_BOUND, MOCK_TEXT, scenario_quote, _run_scenario,
)
from experiments.terminal_editor import MAX_LINE, CommandHistory

MAX_ATTEMPTS = 100
# The full-day seed is a standalone B.2 fixture; the session accumulates its
# own actual simulated charges instead.
SESSION_SCENARIOS = tuple(s for s in SCENARIOS if s != "budget-exhausted")
COMMANDS = ("info", "ask", "scenario", "dry-run", "stats", "save", "help", "exit")
HELP = """info | ask TEXT | scenario [CASE] | dry-run | stats | save | help | exit
OFFLINE SIMULATION ONLY: fixed fixture, no real model or account access.
ask never sends or stores question text in records/history; terminal echo is visible.
Response and token counts are fictional.
scenario lists or selects a fixture; default success. A stopped session stays stopped.
dry-run previews the selected fixture without reserving or sending.
stats reports local simulation timing and fictional costs; save exports sanitized JSON.
100 attempts per session; 2000 characters per question. Exit deletes the temporary ledger.
Real catalog, model and credit commands are unavailable in this mode."""

def complete(line, cursor, _models):
    if cursor != len(line):
        return []
    if not any(c.isspace() for c in line):
        return [cmd for cmd in COMMANDS if cmd.startswith(line)]
    if line.startswith("scenario "):
        return ["scenario " + s for s in SESSION_SCENARIOS if s.startswith(line[9:])]
    return []

class SimulationHistory(CommandHistory):
    """Only fixed commands/scenario values; never save free-text questions."""
    def add(self, line):
        value = line.strip()
        if value in ("info", "scenario", "dry-run", "stats", "save", "help", "exit") or (
                value.startswith("scenario ") and value[9:] in SESSION_SCENARIOS):
            super().add(value)

def now():
    return datetime.now(timezone.utc).isoformat()

def flags():
    return {"mode": "offline simulation", "simulation": True, "fictional_prices_and_credit": True,
            "network_used": False, "inference_enabled": False, "real_ledger_used": False,
            "spending_authorized": False, "question_text_retained": False}

class SimulationConsole:
    def __init__(self, export_dir, version):
        self.export_dir = Path(export_dir)
        self.version = version
        self.scenario = "success"
        self.records = []
        self.started_at = now()
        self.session_id = uuid4().hex
        self._folder = TemporaryDirectory(prefix="mcp-ine-f4-session-")
        self._path = Path(self._folder.name) / "simulation.sqlite"
        try:
            self._ledger = Budget(self._path)
        except BaseException:
            self._folder.cleanup()
            raise
        self.closed = False

    def close(self):
        if not self.closed:
            self._folder.cleanup()
            self.closed = True

    def require_open(self):
        if self.closed:
            raise ValueError("Simulation session closed")

    def info(self):
        self.require_open()
        return {**flags(), "version": self.version, "session_id": self.session_id,
                "model": "mock/model", "scenario": self.scenario,
                "input_bound": INPUT_BOUND, "output_bound": OUTPUT_BOUND,
                "max_attempts": MAX_ATTEMPTS, "attempts": len(self.records),
                "ledger": self._ledger.status()}

    def preview(self):
        self.require_open()
        before = self._ledger.status()
        result = {**flags(), "scenario": self.scenario, "would_allow": False,
                  "reserved": False, "reservation_created": False,
                  "mock_calls": 0, "ledger": before,
                  "note": "Reservation preview only; a fixture may fail later."}
        if len(self.records) >= MAX_ATTEMPTS:
            result["blocked_reason"] = "session_attempt_limit"
            return result
        try:
            report = dry_run(self._ledger, scenario_quote(self.scenario),
                             INPUT_BOUND, OUTPUT_BOUND,
                             authorized=self.scenario != "unauthorized")
        except BudgetDenied:
            result["blocked_reason"] = "simulated_preflight_or_budget_denied"
        else:
            result.update(report)
        return result

    def ask(self, question):
        self.require_open()
        if not isinstance(question, str) or not question.strip() or len(question) > MAX_QUESTION_CHARS:
            raise ValueError("Invalid question length")
        if len(self.records) >= MAX_ATTEMPTS:
            raise ValueError("Session attempt limit")
        if self.scenario not in SESSION_SCENARIOS:
            raise ValueError("Unknown session scenario")
        # No prompt passed to the fixture and no prompt content retained.
        start = perf_counter_ns()
        result = _run_scenario(self.scenario, self._ledger, self._path)
        record = {**result, "attempt": len(self.records) + 1, "recorded_at": now(),
                  "question_characters": len(question),
                  "local_elapsed_us": (perf_counter_ns() - start) // 1000,
                  "provider_latency_us": None,
                  "response": MOCK_TEXT if result["outcome"] == "success" else None}
        self.records.append(record)
        return record

    def stats(self):
        self.require_open()
        known = [r for r in self.records if r["usage"] is not None]
        dispatched = [r for r in self.records if r["mock_calls"]]
        latency = [r["local_elapsed_us"] for r in self.records]
        return {**self.info(), "outcomes": dict(Counter(r["outcome"] for r in self.records)),
                "mock_calls": sum(r["mock_calls"] for r in dispatched),
                "calls_with_known_usage": len(known),
                "calls_with_unknown_usage": len(dispatched) - len(known),
                "known_prompt_tokens": sum(r["usage"]["prompt_tokens"] for r in known),
                "known_completion_tokens": sum(r["usage"]["completion_tokens"] for r in known),
                "calls_with_unknown_cost": sum(r["actual_nano_usd"] is None for r in dispatched),
                "local_elapsed_us_total": sum(latency),
                "local_elapsed_us_mean": sum(latency) / len(latency) if latency else None,
                "provider_latency_us": None}

    def save(self):
        self.require_open()
        directory = private_directory(self.export_dir)
        report = {**flags(), "version": self.version, "session_id": self.session_id,
                  "started_at": self.started_at, "saved_at": now(),
                  "stats": self.stats(), "records": self.records}
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = directory / ("openrouter-simulation-" + stamp + "-" + uuid4().hex + ".json")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=True, indent=2)
        return path

    def command(self, line):
        if len(line) > MAX_LINE:
            raise ValueError("Command too long")
        cmd, _, arg = line.strip().partition(" ")
        arg = arg.strip()
        def emit(obj):
            print(json.dumps(obj, ensure_ascii=True, indent=2))
        if not cmd:
            return True
        if cmd == "exit" and not arg:
            return False
        if cmd == "help" and not arg:
            print(HELP)
        elif cmd == "info" and not arg:
            emit(self.info())
        elif cmd == "scenario":
            if arg:
                if arg not in SESSION_SCENARIOS:
                    raise ValueError("Unknown simulation scenario")
                self.scenario = arg
            emit({"scenario": self.scenario, "available": SESSION_SCENARIOS, **flags()})
        elif cmd == "ask" and arg:
            emit(self.ask(arg))
        elif cmd == "dry-run" and not arg:
            emit(self.preview())
        elif cmd == "stats" and not arg:
            emit(self.stats())
        elif cmd == "save" and not arg:
            print("Saved offline simulation: " + self.save().name)
        else:
            print("Unknown or unavailable command in offline simulation. Use help.")
        return True
