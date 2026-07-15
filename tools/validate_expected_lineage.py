"""Small answer-key validator; lineage extraction remains the demo task."""
import json
from pathlib import Path


def validate(path: str = "expected/outstanding_loan_balance_lineage.json") -> None:
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    target = document["target"]
    assert target["table"] == "LOAN_PORTFOLIO_MART"
    assert target["column"] == "OUTSTANDING_LOAN_BALANCE"
    assert len(document["nodes"]) >= 7
    assert any(node["column"] == "PAYMENT_TXN.PRINCIPAL_COMPONENT" for node in document["nodes"])
    assert any(hop["graph"] == "compute_outstanding_balance" for hop in document["hops"])


if __name__ == "__main__":
    validate()
    print("expected lineage answer key is structurally valid")
