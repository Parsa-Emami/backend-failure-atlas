from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator
import yaml

from .labs import ENGINE, LABS


def validate(root: Path, schema: str, value: object) -> None:
    path = root / "schemas" / f"{schema}.schema.json"
    contract = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(contract)
    Draft202012Validator(contract).validate(value)


def catalog(root: Path) -> dict[str, dict]:
    result = {}
    for path in sorted((root / "cases").glob("*/case.yaml")):
        if path.parent.name == "_template":
            continue
        case = yaml.safe_load(path.read_text(encoding="utf-8"))
        validate(root, "case", case)
        ident = case["id"]
        if ident in result or path.parent.name != f'{ident.lower()}-{case["slug"]}':
            raise ValueError(f"Duplicate case ID or mismatched directory: {path.parent.name}")
        result[ident] = case
    if {i for i, c in result.items() if c["status"] == "ready"} != set(LABS):
        raise ValueError("Ready case catalog and executable registry differ")
    if set(ENGINE) != set(LABS) or any(result[i]["engine"] != ENGINE[i] for i in ENGINE):
        raise ValueError("Case engine metadata and executable registry differ")
    return result
