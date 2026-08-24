from typing import Any, Dict, List, Optional


def simulate_growth_one(size_mm: float, days: int) -> List[float]:
    s = float(size_mm)
    sizes = []
    for _ in range(int(days)):
        if s < 12.0:
            s += 1.0
        else:
            s += 2.0
        sizes.append(s)
    return sizes


def compute_projection(sizes: List[float], counts: List[int], days: int) -> Dict[str, Any]:
    fol = []
    for s, c in zip(sizes, counts):
        n = int(c) if c is not None else 1
        fol.extend([float(s)] * n)
    if not fol:
        return {
            "grouped": [],
            "day_when_first_cross_12": None,
            "early_scan_flag": False,
            "pct_over_16_final": 0.0,
        }

    total = len(fol)
    day_cross = None
    projected_final = []
    for s in fol:
        daily = simulate_growth_one(s, days)
        for idx, val in enumerate(daily, start=1):
            if val >= 12.0:
                if day_cross is None or idx < day_cross:
                    day_cross = idx
                break
        projected_final.append(daily[-1] if daily else s)

    pct_over_16_final = sum(1 for v in projected_final if v > 16.0) / total

    grouping: Dict[int, int] = {}
    for s, c in zip(sizes, counts):
        k = int(round(float(s)))
        grouping[k] = grouping.get(k, 0) + (int(c) if c is not None else 1)
    grouped_display = []
    for k in sorted(grouping.keys()):
        rep_proj = simulate_growth_one(float(k), days)[-1] if days > 0 else float(k)
        grouped_display.append({"size": k, "count": grouping[k], "projected": int(round(rep_proj))})

    all_inputs_lt_12 = all(float(s) < 12.0 for s in fol)
    crosses_before_or_on = day_cross is not None and day_cross <= days
    early_scan_flag = bool(all_inputs_lt_12 and crosses_before_or_on)

    return {
        "grouped": grouped_display,
        "day_when_first_cross_12": day_cross,
        "early_scan_flag": early_scan_flag,
        "pct_over_16_final": pct_over_16_final,
    }


def build_ovary_projection_text(name: str, sizes: List[float], counts: List[int], days: int) -> str:
    if not sizes:
        return f"{name}: No follicles.\n"
    proj = compute_projection(sizes, counts, days)
    grouped = proj.get("grouped", [])
    if not grouped:
        return f"{name}: No follicles to project.\n"
    lines = [f"{item['size']}({item['count']}) → {item['projected']}({item['count']})" for item in grouped]
    return f"{name}:\n" + "\n".join(lines) + "\n"


def compute_trigger_day(sizes: List[float], counts: List[int], days: int) -> Optional[int]:
    fol = []
    for s, c in zip(sizes, counts):
        n = int(c) if c is not None else 1
        fol.extend([float(s)] * n)
    if not fol:
        return None
    total = len(fol)
    threshold = 0.8 * total
    current = [float(s) for s in fol]
    for day in range(1, int(days) + 1):
        for i in range(len(current)):
            if current[i] < 12.0:
                current[i] += 1.0
            else:
                current[i] += 2.0
        count_16 = sum(1 for v in current if v > 16.0)
        if count_16 > threshold:
            return day
    return None
