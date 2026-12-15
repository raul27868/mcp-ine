"""F4.4A: discover real MCP metadata only; no tool invocation or LLM."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys

from experiments import mcp_explorer
from experiments.response_diagnostics import OPERATIONS, TABLES, GROUPS, VALUES, DATA

VERSION = "0.1.0"
REQUIRED = (OPERATIONS, TABLES, GROUPS, VALUES, DATA)
RESULTS = Path("/opt/mcp-ine/private/f4-4a")


class InventoryError(ValueError):
    pass


def schema_digest(schema):
    return hashlib.sha256(json.dumps(schema, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def summarize(tools):
    """Check inventory shape, not semantic compatibility or schema conformance."""
    by_name = {}
    for tool in tools:
        if not isinstance(tool, dict):
            raise InventoryError("invalid_tool")
        name = tool.get("name")
        if not isinstance(name, str) or not name or name in by_name:
            raise InventoryError("invalid_or_duplicate_name")
        by_name[name] = tool
    missing = [name for name in REQUIRED if name not in by_name]
    if missing:
        raise InventoryError("required_tools_missing")
    rows = []
    for name in REQUIRED:
        tool = by_name[name]
        inputs, outputs = tool.get("inputSchema"), tool.get("outputSchema")
        if not isinstance(inputs, dict) or inputs.get("type") != "object":
            raise InventoryError("invalid_input_schema")
        if outputs is not None and (not isinstance(outputs, dict) or outputs.get("type") != "object"):
            raise InventoryError("invalid_output_schema")
        rows.append({"name": name, "input_sha256": schema_digest(inputs),
                     "output_sha256": schema_digest(outputs) if outputs is not None else None})
    return rows


class DiscoveryExplorer(mcp_explorer.Explorer):
    """Only the fixed discovery path is exposed; no interactive commands."""
    async def console(self, reader=None):
        self.discovered = await self.list_all("tools")


async def inventory(args, sdk=None):
    explorer = DiscoveryExplorer(args.timeout, args.results_dir, output=lambda _: None)
    # A non-None reader prevents run() selecting an interactive editor. The
    # overridden console ignores it and never dispatches user commands.
    await mcp_explorer.run(args, explorer=explorer, sdk=sdk, reader=False)
    if explorer.session is not None or not explorer.record["closed_at_utc"]:
        raise InventoryError("session_not_closed")
    operations = explorer.record["operations"]
    methods = [entry["method"] for entry in operations]
    if (len(methods) < 2 or methods[0] != "initialize"
            or any(method != "tools/list" for method in methods[1:])
            or any(entry["status"] != "ok" for entry in operations)):
        raise InventoryError("unexpected_operations")
    # Keep the original metadata snapshot after a successful transport close,
    # even if a required schema later fails the inventory check.
    snapshot = explorer.save()
    try:
        rows = summarize(explorer.discovered)
    except InventoryError as exc:
        rows, issue = [], str(exc)
    else:
        issue = None
    if not explorer.record["official_commit"] and issue is None:
        issue = "official_commit_unavailable"
    return {"version": VERSION, "mode": "metadata-only", "status": "inventory_ready" if issue is None else "inventory_incomplete",
            "issue": issue, "official_commit": explorer.record["official_commit"],
            "sdk_version": explorer.record["sdk_version"],
            "tools_received": len(explorer.discovered), "list_pages": len(methods)-1,
            "required_tools": rows, "tools_call_count": 0, "real_llm_calls": 0,
            "ledger_used": False, "session_closed": True,
            "schema_compatibility_verified": False, "snapshot": str(snapshot)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--uv", type=Path, default=Path("/opt/mcp-ine/bin/uv"))
    parser.add_argument("--mcp-dir", type=Path, default=Path("/opt/mcp-ine/ine-mcp"))
    parser.add_argument("--timeout", type=mcp_explorer.positive_timeout, default=30)
    args = parser.parse_args()
    args.results_dir = RESULTS
    try:
        result = asyncio.run(inventory(args))
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0 if result["status"] == "inventory_ready" else 1
    except KeyboardInterrupt:
        print("Inventory interrupted.", file=sys.stderr)
        return 130
    except Exception as exc:
        print("Inventory failed: " + type(exc).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
