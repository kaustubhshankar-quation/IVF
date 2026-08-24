import re
from typing import List, Tuple


def parse_follicles(input_str: str) -> Tuple[List[float], List[int]]:
    if not input_str:
        return [], []
    s = input_str.strip()
    if not s:
        return [], []
    sizes: List[float] = []
    counts: List[int] = []
    parts = [p.strip() for p in re.split(r"[,\n]+", s) if p.strip()]
    for part in parts:
        try:
            if "(" in part and ")" in part:
                left, right = part.split("(", 1)
                size = float(left.strip())
                count = int(right.strip().rstrip(")"))
            elif " " in part:
                left, right = part.split(None, 1)
                size = float(left.strip())
                count = int(right.strip())
            else:
                size = float(part)
                count = 1
        except Exception:
            continue
        sizes.append(size)
        counts.append(count)
    return sizes, counts


def fol_text(sizes: List[float], counts: List[int]) -> str:
    if not sizes:
        return ""
    parts = []
    for i, s in enumerate(sizes):
        cnt = counts[i] if i < len(counts) else 1
        parts.append(f"{s}({cnt})")
    return ",".join(parts)
