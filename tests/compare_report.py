"""Compare complete report structure and values with a small floating tolerance."""

import json
import math
from pathlib import Path
import sys


def compare(left: object, right: object, path: str = "$") -> None:
    if isinstance(left, float) and isinstance(right, float):
        if not math.isclose(left, right, rel_tol=1e-9, abs_tol=1e-12):
            raise AssertionError(f"{path}: {left} differs from {right}")
    elif isinstance(left, dict) and isinstance(right, dict):
        if left.keys() != right.keys():
            raise AssertionError(f"{path}: field names differ")
        for key, item in left.items():
            compare(item, right[key], f"{path}.{key}")
    elif isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            raise AssertionError(f"{path}: list lengths differ")
        for index, (a, b) in enumerate(zip(left, right, strict=True)):
            compare(a, b, f"{path}[{index}]")
    elif type(left) is not type(right) or left != right:
        raise AssertionError(f"{path}: {left!r} differs from {right!r}")


if __name__ == "__main__":
    paths = [Path(value) for value in sys.argv[1:]]
    compare(*(json.loads(path.read_text(encoding="utf-8")) for path in paths))
    print("Report reproduced within floating-point tolerance.")
