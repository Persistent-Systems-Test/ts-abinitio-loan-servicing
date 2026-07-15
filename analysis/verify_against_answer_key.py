"""Read-only GATE 1 check: diff generated analysis/LINEAGE.json against the
checked-in answer key expected/outstanding_loan_balance_lineage.json.

Confirms the 7 source nodes and the 6 answer-key hops reproduce with matching
graph / transform / stage_column. Does NOT modify any source artifact or key.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = json.loads((ROOT / "expected/outstanding_loan_balance_lineage.json").read_text())
GEN = json.loads((ROOT / "analysis/LINEAGE.json").read_text())["outstanding_loan_balance_lineage"]

errors = []

# 1. target identity
kt, gt = KEY["target"], GEN["target"]
if (kt["system"], kt["table"], kt["column"]) != (gt["system"], gt["table"], gt["column"]):
    errors.append(f"target mismatch: {gt} != {kt}")

# 2. source nodes: column -> (graph, transform, stage_column)
gen_nodes = {n["column"]: (n["graph"], n["transform"], n["stage_column"])
             for n in GEN["source_column_nodes"]}
for kn in KEY["nodes"]:
    got = gen_nodes.get(kn["column"])
    want = (kn["graph"], kn["transform"], kn["stage_column"])
    if got is None:
        errors.append(f"missing source node: {kn['column']}")
    elif got != want:
        errors.append(f"source node mismatch for {kn['column']}: {got} != {want}")

# 3. answer-key hops must appear as generated column edges (match output stage_column + graph + transform)
gen_edges = {(e["stage_column"], e["graph"], e["transform"]) for e in GEN["column_edges"]}
for kh in KEY["hops"]:
    triple = (kh["output"], kh["graph"], kh["transform"])
    if triple not in gen_edges:
        errors.append(f"missing/renamed answer-key hop: {triple}")

if errors:
    print("GATE 1 FAIL")
    for e in errors:
        print(" -", e)
    sys.exit(1)
print(f"GATE 1 PASS: {len(KEY['nodes'])} source nodes and {len(KEY['hops'])} answer-key hops reproduced.")
