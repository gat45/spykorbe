"""Allow one last printed decimal of drift only on continuous error metrics."""
from decimal import Decimal
from pathlib import Path
import re
import sys

def compare(reference, actual):
    pattern = re.compile(r"(mse|persist|trend)=([0-9]+\.[0-9]{8})")
    for line, (before, after) in enumerate(zip(reference.splitlines(), actual.splitlines(), strict=True), 1):
        for a,b in zip(before.split(), after.split(), strict=True):
            if a == b:
                continue
            x, y = pattern.fullmatch(a), pattern.fullmatch(b)
            if (not x or not y or x[1]!=y[1] or
                    abs(Decimal(x[2])-Decimal(y[2]))>Decimal("0.00000001")):
                raise ValueError(f"Audit line {line}: expected {a}, got {b}")

if __name__=="__main__":
    compare(Path(sys.argv[1]).read_text(),Path(sys.argv[2]).read_text())
