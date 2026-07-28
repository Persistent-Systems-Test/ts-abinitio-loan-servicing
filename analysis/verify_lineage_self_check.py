"""Read-only structural self-check for analysis/LINEAGE.json.

GATE 1 for a non-default TARGET_ATTRIBUTE: the checked-in answer key
(expected/outstanding_loan_balance_lineage.json) has no INTEREST_RATE target, so
instead of diffing against it this script proves every node/hop in the generated
chain resolves to a real artifact reference:

* every graph file, transform file and referenced DML/SQL path exists;
* every hop rule appears verbatim in its transform;
* every stage column exists in the DML that carries it;
* the terminal column exists in the Teradata mart DDL and in the load INSERT;
* the chain is connected end to end with no dangling nodes;
* the outstanding-balance answer key still validates unchanged.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LINEAGE = REPO_ROOT / "analysis" / "LINEAGE.json"
MART_DDL = REPO_ROOT / "sql" / "teradata" / "reference_and_mart.sql"
LOAD_GRAPH = REPO_ROOT / "graphs" / "load_loan_portfolio_mart.mp"
ANSWER_KEY = REPO_ROOT / "expected" / "outstanding_loan_balance_lineage.json"

STAGE_DML = {
    "loan_account_snapshot": "dml/loan_account_snapshot.dml",
    "loan_balance_calc": "dml/loan_balance_calc.dml",
    "loan_portfolio_mart": "dml/loan_portfolio_mart.dml",
}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def dml_fields(relative_path: str) -> set[str]:
    text = read(REPO_ROOT / relative_path)
    return set(re.findall(r"^\s*(?:decimal|string|date)\([^)]*\)\s+(\w+);", text, re.MULTILINE))


def check(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def main() -> int:
    document = json.loads(read(LINEAGE))
    attribute = document["INTEREST_RATE"]
    failures: list[str] = []

    for graph in document["graph_nodes"]:
        check((REPO_ROOT / graph["file"]).is_file(), f"missing graph export {graph['file']}", failures)
        for component in graph["components"]:
            for key in ("transform", "sql_file", "record_format", "input_record_format", "output_record_format"):
                reference = component.get(key)
                if reference and "+" not in reference:
                    check((REPO_ROOT / reference).is_file(), f"missing {key} {reference}", failures)

    for hop in attribute["hops"]:
        transform = REPO_ROOT / hop["transform"]
        check(transform.is_file(), f"missing transform {hop['transform']}", failures)
        if transform.is_file():
            normalized = " ".join(read(transform).split())
            check(
                " ".join(hop["rule"].split()) in normalized,
                f"rule not found in {hop['transform']}: {hop['rule']}",
                failures,
            )

    for edge in attribute["column_edges"]:
        for endpoint in (edge["from"], edge["to"]):
            record, _, field = endpoint.rpartition(".")
            if record in STAGE_DML:
                check(
                    field in dml_fields(STAGE_DML[record]),
                    f"{field} absent from {STAGE_DML[record]}",
                    failures,
                )

    edges = attribute["column_edges"]
    for previous, current in zip(edges, edges[1:]):
        check(
            previous["to"] == current["from"],
            f"chain break: {previous['to']} != {current['from']}",
            failures,
        )
    source_columns = {node["column"] for node in attribute["source_column_nodes"]}
    check(edges[0]["from"] in source_columns, "first edge does not start at a source column", failures)

    target = attribute["target"]
    terminal = f"{target['table']}.{target['column']}"
    check(edges[-1]["to"] == terminal, f"last edge does not end at {terminal}", failures)

    mart_ddl = read(MART_DDL)
    check(
        re.search(rf"^\s*{target['column']}\s+{re.escape(target['data_type'])},?$", mart_ddl, re.MULTILINE)
        is not None,
        f"{target['column']} {target['data_type']} absent from {MART_DDL.name}",
        failures,
    )
    load_graph = read(LOAD_GRAPH)
    check(target["column"] in load_graph, f"{target['column']} absent from the load INSERT column list", failures)
    check(f":{target['column']}" in load_graph, f":{target['column']}? absent from the load INSERT VALUES list", failures)
    check(
        target["column"].lower() in dml_fields("dml/loan_portfolio_mart.dml"),
        "interest_rate absent from dml/loan_portfolio_mart.dml",
        failures,
    )

    answer_key = json.loads(read(ANSWER_KEY))
    check(
        answer_key["target"]["column"] == "OUTSTANDING_LOAN_BALANCE",
        "answer key target changed; it must stay read-only",
        failures,
    )
    check(
        not any(node["column"] == f"{target['table']}.{target['column']}" for node in answer_key["nodes"]),
        "answer key unexpectedly contains the new attribute",
        failures,
    )
    validator = subprocess.run(
        [sys.executable, "tools/validate_expected_lineage.py"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    check(validator.returncode == 0, f"answer-key validator failed: {validator.stderr.strip()}", failures)

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    print(
        f"PASS: {len(attribute['hops'])} hops and {len(attribute['source_column_nodes'])} source node(s) "
        f"for {document['metadata']['target_attribute']} resolve to real artifacts; answer key unchanged"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
