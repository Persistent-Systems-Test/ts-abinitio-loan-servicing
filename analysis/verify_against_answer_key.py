"""Read-only structural coverage check for the canonical lineage."""

from __future__ import annotations

import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent.parent


def load(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    lineage = load(ROOT / "analysis" / "LINEAGE.json")
    answer = load(ROOT / "expected" / "outstanding_loan_balance_lineage.json")
    actual = lineage["outstanding_loan_balance_lineage"]
    actual_nodes = {
        (node["column"], node["graph"], node["transform"], node["stage_column"])
        for node in actual["source_column_nodes"]
    }
    expected_nodes = {
        (node["column"], node["graph"], node["transform"], node["stage_column"])
        for node in answer["nodes"]
    }
    actual_edges = actual["column_edges"]
    missing_nodes = sorted(expected_nodes - actual_nodes)

    def same_edge(expected):
        for edge in actual_edges:
            if (
                edge["to"] == expected["output"]
                and edge["graph"] == expected["graph"]
                and edge["transform"] == expected["transform"]
            ):
                return edge
        return None

    missing_hops = []
    for expected in answer["hops"]:
        edge = same_edge(expected)
        if edge is None:
            missing_hops.append(expected["output"])

    problems = []
    if missing_nodes:
        problems.append("missing source nodes:\n  " + "\n  ".join(map(str, missing_nodes)))
    if missing_hops:
        problems.append("missing hops:\n  " + "\n  ".join(missing_hops))
    if problems:
        print("FAIL: answer-key coverage mismatch")
        print("\n".join(problems))
        return 1
    print(
        "PASS: canonical LINEAGE.json covers all 7 answer-key source nodes "
        "and all 6 answer-key hops"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
