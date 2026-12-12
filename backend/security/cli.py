"""Private local ledger administration. Never makes provider requests."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from backend import __version__
from backend.security.budget import Budget, BudgetDenied
from backend.security.preflight import Quote, dry_run

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("command", choices=["demo", "status", "stop"])
    parser.add_argument("--ledger", default="/opt/mcp-ine/private/budget.sqlite")
    args = parser.parse_args()
    try:
        if args.command == "demo":
            # Never open the real ledger for a fictitious simulation.
            with TemporaryDirectory() as folder:
                ledger = Budget(Path(folder) / "demo.sqlite")
                quote = Quote("mock/model", "0.30", "1.20", "0",
                              "2", "5", datetime.now(timezone.utc), True)
                result = dry_run(ledger, quote, 12000, 1500, authorized=True)
                result["ledger"] = ledger.status()
                result["fictional_prices_and_credit"] = True
        else:
            ledger = Budget(Path(args.ledger))
            if args.command == "stop":
                ledger.stop()
            result = ledger.status()
        print(json.dumps(result, indent=2))
    except (BudgetDenied, OSError, ValueError) as exc:
        # Never echo exception details, paths or key content.
        print("ERROR: local security check failed (" + type(exc).__name__ + ")")
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
