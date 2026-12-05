"""Run the UnderCover Agent from the command line.

`uv run -m agent` works every waiting claim in queue order;
`uv run -m agent CLM-1001` works one claim.
"""

import sys

from agent.main import run, waiting_claims


def main(argv: list[str] | None = None) -> None:
    """Work the given claims, or every waiting claim."""
    claim_ids = argv if argv else waiting_claims()
    for claim_id in claim_ids:
        print(f"\n=== {claim_id} ===")
        print(run(claim_id, thread_id=f"{claim_id}"))


if __name__ == "__main__":
    main(sys.argv[1:])
