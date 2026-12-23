#!/usr/bin/env python3
"""Structural schema validation for the generated public data layer."""
from __future__ import annotations
import json, math, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "data" / "v2"
SCHEMA = json.loads((ROOT / "public_build" / "schema" / "v2.json").read_text())
TY = {"int": int, "list": list, "dict": dict, "str": str, "float": float}


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, o


def main():
    fails = []
    for fname, spec in SCHEMA["files"].items():
        p = D / fname
        if not p.exists():
            fails.append(f"{fname}: missing"); continue
        raw = p.read_text()
        try:
            obj = json.loads(raw)
        except Exception as e:
            fails.append(f"{fname}: invalid JSON: {e}"); continue
        if "NaN" in raw or "Infinity" in raw:
            fails.append(f"{fname}: contains NaN/Infinity, which is not valid JSON")
        for key in spec["required"]:
            if key not in obj:
                fails.append(f"{fname}: missing required key {key!r}")
        for key, ty in spec.get("types", {}).items():
            if key in obj and not isinstance(obj[key], TY[ty]):
                fails.append(f"{fname}: {key} is {type(obj[key]).__name__}, expected {ty}")
        # every numeric leaf must be finite and JSON-round-trippable
        for path, v in walk(obj, fname):
            if isinstance(v, float) and not math.isfinite(v):
                fails.append(f"{fname}: non-finite at {path}")
        # rates must be in [0,1]
        for path, v in walk(obj, fname):
            if isinstance(v, (int, float)) and path.endswith((".schema_validity",
                                                              ".abstention_rate",
                                                              ".accuracy_on_decided")):
                if v is not None and not (0 <= v <= 1):
                    fails.append(f"{fname}: rate out of [0,1] at {path}: {v}")
    for f in fails:
        print("FAIL", f)
    print(f"schema: {len(SCHEMA['files'])} files validated, {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
