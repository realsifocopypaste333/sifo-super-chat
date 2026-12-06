#!/usr/bin/env python3
"""Non-destructive SIFO legacy inventory and backup CLI."""
from __future__ import annotations

import argparse
import json
import os
import sys

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sifo_next.migration import create_backup, inventory


def main():
    parser = argparse.ArgumentParser(description="Inventory or back up legacy SIFO data without modifying it.")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("inventory", "backup"):
        command = sub.add_parser(name)
        command.add_argument("--source-db", required=True)
        command.add_argument("--vault-dir", required=True)
        command.add_argument("--provider-key-file")
        if name == "backup":
            command.add_argument("--destination-dir", required=True)
    args = parser.parse_args()
    state_dir = Path(os.getenv("SIFO_NEXT_STATE_DIR", Path(args.source_db).expanduser().parent))
    key_file = args.provider_key_file or os.getenv(
        "SIFO_NEXT_PROVIDER_VAULT_KEY_PATH", str(state_dir / "provider-vault.key")
    )
    if args.action == "inventory":
        result = inventory(args.source_db, args.vault_dir, key_file)
    else:
        result = create_backup(args.source_db, args.vault_dir, args.destination_dir, key_file)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.action == "inventory" and result["sqlite_quick_check"] != "ok":
        return 2
    if args.action == "backup" and result["backup_database_quick_check"] != "ok":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
