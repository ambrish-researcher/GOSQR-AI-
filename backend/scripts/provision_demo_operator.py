"""CLI utility for server-side provisioning of a verified Firebase UID on Nexus Technologies."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.demo_provisioning import provision_sample_operator
from app.services.seed_nexus import NEXUS_COMPANY_ID, seed_nexus_technologies
from app.services.store import store


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Provision a verified Firebase UID as operations_director on nexus-tech."
    )
    parser.add_argument("--uid", required=True, help="Verified Firebase Auth UID")
    parser.add_argument(
        "--role",
        default="operations_director",
        choices=["operations_director", "company_admin"],
        help="Authoritative role to assign on nexus-tech",
    )
    args = parser.parse_args()

    if not store.get_company(NEXUS_COMPANY_ID):
        seed_nexus_technologies(store)

    saved = provision_sample_operator(store, uid=args.uid, role=args.role, actor_uid="cli-admin")
    masked = f"{args.uid[:6]}...{args.uid[-4:]}" if len(args.uid) > 10 else "***"
    print(f"Provisioned {masked} with role={saved['role']} on {NEXUS_COMPANY_ID}")


if __name__ == "__main__":
    main()
