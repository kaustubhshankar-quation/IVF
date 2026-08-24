import inspect
import os
import random
import re
import sys
import traceback
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from ..config import ML_DIR
from .follicles import parse_follicles
from .projection import (
    build_ovary_projection_text,
    compute_projection,
    compute_trigger_day,
)

visit1_loaded = False
visitn_loaded = False
import_errors: List[str] = []
predict_visit1_dose = None
predict_visitN_dose = None


def bootstrap_ml() -> None:
    global visit1_loaded, visitn_loaded, predict_visit1_dose, predict_visitN_dose, import_errors
    import_errors = []
    ml_path = str(ML_DIR)
    if ml_path not in sys.path:
        sys.path.insert(0, ml_path)
    os.chdir(ml_path)

    try:
        from visit_1 import predict_visit1_dose as v1  # type: ignore

        predict_visit1_dose = v1
        visit1_loaded = True
    except Exception:
        import_errors.append("visit_1:\n" + traceback.format_exc())
        visit1_loaded = False

    try:
        from next_visit import predict_visitN_dose as vn  # type: ignore

        predict_visitN_dose = vn
        visitn_loaded = True
    except Exception:
        import_errors.append("next_visit:\n" + traceback.format_exc())
        visitn_loaded = False


def warmup_models() -> None:
    if visit1_loaded and predict_visit1_dose is not None:
        try:
            predict_visit1_dose(
                age=30,
                bmi=25.0,
                amh=1.0,
                afc=8,
                left_follicle_sizes=[3.0],
                left_follicle_counts=[1],
                right_follicle_sizes=[4.0],
                right_follicle_counts=[1],
            )
        except Exception:
            pass


def status() -> Dict[str, Any]:
    return {
        "visit1_loaded": visit1_loaded,
        "visitn_loaded": visitn_loaded,
        "import_errors": import_errors,
    }


def round_to_half(x: Optional[float]) -> Optional[float]:
    if x is None:
        return None
    try:
        return round(float(x) * 2) / 2
    except Exception:
        return x


def _to_number(v: Any) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v)
    m = re.search(r"[-+]?\d*\.?\d+", s)
    return float(m.group(0)) if m else None


def safe_model_call(model_func, kwargs_map: dict) -> Tuple[bool, Any]:
    if model_func is None:
        return False, "model function is None"
    try:
        return True, model_func(**kwargs_map)
    except TypeError as e_kw:
        kw_err = e_kw
    except Exception:
        return False, traceback.format_exc()
    try:
        sig = inspect.signature(model_func)
        params = list(sig.parameters.keys())
        args = []
        for p in params:
            if p in kwargs_map:
                args.append(kwargs_map[p])
            else:
                if sig.parameters[p].default is not inspect._empty:
                    continue
                raise RuntimeError(f"Missing required param '{p}'")
        try:
            return True, model_func(*args)
        except Exception:
            return False, traceback.format_exc()
    except Exception:
        return False, f"All call attempts failed: {kw_err}"


def _choose_best_mode_from_row(row: pd.Series, df: pd.DataFrame) -> Tuple[Optional[float], Optional[float]]:
    best_val = None
    best_acc = None
    for col in df.columns:
        if not str(col).startswith("Pred_value_"):
            continue
        mode = str(col).replace("Pred_value_", "")
        acc_col = f"Acc_{mode}"
        try:
            acc = row.get(acc_col)
            acc_num = float(acc) if acc is not None and not pd.isna(acc) else None
        except Exception:
            acc_num = None
        val = row.get(col)
        if best_acc is None and acc_num is None:
            if best_val is None and val is not None and not pd.isna(val):
                best_val = val
                best_acc = None
        else:
            if acc_num is not None and (best_acc is None or acc_num > best_acc):
                best_val = val
                best_acc = acc_num
    if best_val is not None and not pd.isna(best_val):
        try:
            best_val = float(best_val)
        except Exception:
            pass
    return best_val, (best_acc if best_acc is not None else None)


def parse_visit1_prediction_df(pred_df: pd.DataFrame) -> Dict[str, Any]:
    out = {
        "rFSH": None,
        "HMG": None,
        "duration": None,
        "dose_accuracy": None,
        "duration_accuracy": None,
        "cetrorelix": False,
        "trigger_shot": False,
    }
    if pred_df is None or pred_df.empty:
        return out
    try:
        df = pred_df.copy()
        if "Target" not in df.columns and "target" in df.columns:
            df = df.rename(columns={"target": "Target"})
        df["Target_lc"] = df["Target"].astype(str).str.lower()
        rfsh_dose_val = rfsh_dose_acc = None
        rfsh_dur_val = rfsh_dur_acc = None
        hmg_dose_val = hmg_dose_acc = None
        hmg_dur_val = hmg_dur_acc = None
        for _, row in df.iterrows():
            t = row["Target_lc"]
            if "rfsh" in t and "dose" in t:
                rfsh_dose_val, rfsh_dose_acc = _choose_best_mode_from_row(row, df)
            elif "rfsh" in t and "duration" in t:
                rfsh_dur_val, rfsh_dur_acc = _choose_best_mode_from_row(row, df)
            elif "hmg" in t and "dose" in t:
                hmg_dose_val, hmg_dose_acc = _choose_best_mode_from_row(row, df)
            elif "hmg" in t and "duration" in t:
                hmg_dur_val, hmg_dur_acc = _choose_best_mode_from_row(row, df)
        out["rFSH"] = round_to_half(rfsh_dose_val)
        out["HMG"] = round_to_half(hmg_dose_val)
        out["duration"] = (
            int(rfsh_dur_val)
            if rfsh_dur_val is not None and not pd.isna(rfsh_dur_val)
            else int(hmg_dur_val)
            if hmg_dur_val is not None and not pd.isna(hmg_dur_val)
            else None
        )
        dose_accs = [a for a in (rfsh_dose_acc, hmg_dose_acc) if a is not None]
        dur_accs = [a for a in (rfsh_dur_acc, hmg_dur_acc) if a is not None]
        out["dose_accuracy"] = float(sum(dose_accs) / len(dose_accs)) / 100.0 if dose_accs else None
        out["duration_accuracy"] = float(sum(dur_accs) / len(dur_accs)) / 100.0 if dur_accs else None
    except Exception:
        pass
    return out


def parse_visitN_result(result: Any) -> Dict[str, Any]:
    out = {
        "rFSH": None,
        "HMG": None,
        "duration": None,
        "dose_accuracy": None,
        "duration_accuracy": None,
        "cetrorelix": False,
        "trigger_shot": False,
    }
    if result is None:
        return out
    try:
        preds_df = None
        clinical_decision = None
        if isinstance(result, dict) and "predictions" in result:
            preds_df = result["predictions"]
            clinical_decision = result.get("clinical_decision")
        elif isinstance(result, pd.DataFrame):
            preds_df = result
            try:
                clinical_decision = getattr(result, "attrs", {}).get("clinical_decision")
            except Exception:
                clinical_decision = None
        if isinstance(preds_df, pd.DataFrame):
            parsed = parse_visit1_prediction_df(preds_df)
            out.update(parsed)
        if isinstance(clinical_decision, dict):
            cet = clinical_decision.get("cetrorelix")
            if cet == "trigger":
                out["trigger_shot"] = True
                out["cetrorelix"] = False
                out["rFSH"] = None
                out["HMG"] = None
                out["duration"] = None
            elif cet == "0.25 mg":
                out["cetrorelix"] = True
            else:
                out["cetrorelix"] = False
    except Exception:
        pass
    return out


def extract_prediction_fields(pred: Any) -> Dict[str, Any]:
    out = {
        "rFSH": None,
        "HMG": None,
        "duration": None,
        "dose_accuracy": None,
        "duration_accuracy": None,
        "cetrorelix": False,
        "trigger_shot": False,
    }
    if pred is None:
        return out
    if isinstance(pred, dict) and "predictions" in pred:
        return parse_visitN_result(pred)
    if isinstance(pred, pd.DataFrame):
        return parse_visitN_result(pred)
    try:
        low = {k.lower(): v for k, v in pred.items()} if isinstance(pred, dict) else {}
        for k in ("rfsh", "r_fsh", "r fsh", "rfsh_dose"):
            if k in low:
                out["rFSH"] = round_to_half(_to_number(low[k]))
                break
        for k in ("hmg", "hmg_dose"):
            if k in low:
                out["HMG"] = round_to_half(_to_number(low[k]))
                break
        for k in ("duration", "days", "dur"):
            if k in low:
                val = _to_number(low[k])
                out["duration"] = int(val) if val is not None else None
                break
        out["cetrorelix"] = bool(low.get("cetrorelix") or low.get("cetro") or False)
        out["trigger_shot"] = bool(low.get("trigger_shot") or low.get("trigger") or False)
    except Exception:
        pass
    if out.get("trigger_shot"):
        out["rFSH"] = out["HMG"] = out["duration"] = None
        out["cetrorelix"] = False
    return out


def build_prediction_message(visit_num: int, extracted: Dict[str, Any]) -> str:
    if extracted.get("trigger_shot"):
        return f"Dose recommendation for Visit {visit_num} :\nNo other medication is needed — give trigger shot."
    rFSH = extracted.get("rFSH")
    HMG = extracted.get("HMG")
    duration = extracted.get("duration")
    cet = extracted.get("cetrorelix", False)
    lines: List[str] = []
    dose_parts: List[str] = []
    if rFSH is not None:
        dose_parts.append(f"rFSH = {int(rFSH) if float(rFSH).is_integer() else rFSH}")
    if HMG is not None:
        dose_parts.append(f"HMG = {int(HMG) if float(HMG).is_integer() else HMG}")
    if dose_parts:
        lines.append(f"Dose recommendation for Visit {visit_num} : " + " and ".join(dose_parts) + ".")
    else:
        lines.append(f"Dose recommendation for Visit {visit_num} : Model did not recommend rFSH or HMG.")
    if duration is not None:
        lines.append(f"Duration: Duration of medicine = {int(duration)} days.")
        lines.append(f"Next scan: After {int(duration)} days.")
    else:
        lines.append("Duration: Not provided by model.")
        lines.append("Next scan: Plan per clinic protocol.")
    if cet:
        lines.append("Add cetrorelix acetate and continue HMG + rFSH.")
    else:
        if rFSH is not None or HMG is not None:
            lines.append("Continue HMG + rFSH. **No cetrorelix needed.**")
        else:
            lines.append("No other medication is needed — give **Trigger shot**.")
    return "\n".join(lines)


def _mock_predict_visit1(**kwargs) -> pd.DataFrame:
    age = kwargs.get("age", 30)
    amh = kwargs.get("amh")
    afc = kwargs.get("afc")
    left_counts = kwargs.get("left_counts") or kwargs.get("left_follicle_counts") or []
    right_counts = kwargs.get("right_counts") or kwargs.get("right_follicle_counts") or []
    total_fol = sum(left_counts) + sum(right_counts)
    base = 150
    if amh and amh > 3:
        base = 100
    if afc and afc > 12:
        base = 100
    if age and age > 35:
        base += 50
    r = int(base + random.choice([-25, 0, 25]))
    h = int(max(0, base - 50) + random.choice([-20, 0, 20]))
    dur = 5 + min(5, total_fol)
    rows = [
        {"Target": "visit_1_hmg_dose", "Pred_value_Both": h, "Acc_Both": 60},
        {"Target": "visit_1_hmg_duration", "Pred_value_Both": dur, "Acc_Both": 55},
        {"Target": "visit_1_rfsh_dose", "Pred_value_Both": r, "Acc_Both": 60},
        {"Target": "visit_1_rfsh_duration", "Pred_value_Both": dur, "Acc_Both": 55},
    ]
    return pd.DataFrame(rows)


def _mock_predict_visitN(visit_number: int, **kwargs) -> pd.DataFrame:
    prev_r = kwargs.get("prev_rFSH") or 150
    prev_h = kwargs.get("prev_HMG") or 75
    r = int(float(prev_r) * random.uniform(0.95, 1.05))
    h = int(float(prev_h) * random.uniform(0.95, 1.05))
    dur = kwargs.get("duration") or 4
    rows = [
        {"Target": f"visit_{visit_number}_hmg_dose", "Pred_value_Both": h, "Acc_Both": 58},
        {"Target": f"visit_{visit_number}_hmg_duration", "Pred_value_Both": dur, "Acc_Both": 50},
        {"Target": f"visit_{visit_number}_rfsh_dose", "Pred_value_Both": r, "Acc_Both": 58},
        {"Target": f"visit_{visit_number}_rfsh_duration", "Pred_value_Both": dur, "Acc_Both": 50},
    ]
    return pd.DataFrame(rows)


def _py(v: Any) -> Any:
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except Exception:
        pass
    if hasattr(v, "item"):
        try:
            return v.item()
        except Exception:
            pass
    if isinstance(v, float):
        return float(v)
    if isinstance(v, (int,)):
        return int(v)
    return v


def _clean_extracted(extracted: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(extracted)
    for k in ("rFSH", "HMG", "dose_accuracy", "duration_accuracy"):
        out[k] = _py(out.get(k))
    dur = _py(out.get("duration"))
    out["duration"] = int(dur) if dur is not None else None
    out["cetrorelix"] = bool(out.get("cetrorelix"))
    out["trigger_shot"] = bool(out.get("trigger_shot"))
    return out


def _markers(marker_choice: str, amh: Optional[float], afc: Optional[int]) -> Tuple[Optional[float], Optional[int]]:
    choice = (marker_choice or "Both").strip()
    if choice == "AMH only":
        return (amh if amh and amh > 0 else None), None
    if choice == "AFC only":
        return None, (afc if afc and afc > 0 else None)
    if choice == "None":
        return None, None
    return (amh if amh and amh > 0 else None), (afc if afc and afc > 0 else None)


def _build_projection(left_sizes, left_counts, right_sizes, right_counts, duration, visit_number: int) -> Dict[str, Any]:
    empty = {
        "left_text": "",
        "right_text": "",
        "left": [],
        "right": [],
        "early_scan_flag": False,
        "day_when_first_cross_12": None,
        "trigger_day": None,
        "pct_over_16_final": 0.0,
    }
    all_sizes = (left_sizes or []) + (right_sizes or [])
    all_counts = (left_counts or []) + (right_counts or [])
    if not all_sizes or duration is None:
        return empty
    days = int(duration)
    left_proj = compute_projection(left_sizes, left_counts, days)
    right_proj = compute_projection(right_sizes, right_counts, days)
    proj_all = compute_projection(all_sizes, all_counts, days)
    trigger_day = None
    if visit_number >= 2:
        trigger_day = compute_trigger_day(all_sizes, all_counts, days)
        if trigger_day is None and proj_all.get("pct_over_16_final", 0) >= 0.8:
            trigger_day = days
    return {
        "left_text": build_ovary_projection_text("Left Ovary", left_sizes, left_counts, days),
        "right_text": build_ovary_projection_text("Right Ovary", right_sizes, right_counts, days),
        "left": left_proj.get("grouped", []),
        "right": right_proj.get("grouped", []),
        "early_scan_flag": bool(proj_all.get("early_scan_flag")),
        "day_when_first_cross_12": proj_all.get("day_when_first_cross_12"),
        "trigger_day": trigger_day,
        "pct_over_16_final": proj_all.get("pct_over_16_final", 0.0),
    }


def run_visit1(
    age: int,
    bmi: float,
    marker_choice: str,
    amh: Optional[float],
    afc: Optional[int],
    left_text: str,
    right_text: str,
) -> Tuple[Dict[str, Any], str, Dict[str, Any], Dict[str, Any], str]:
    left_sizes, left_counts = parse_follicles(left_text)
    right_sizes, right_counts = parse_follicles(right_text)
    amh_val, afc_val = _markers(marker_choice, amh, afc)
    model_used = "mock"
    if visit1_loaded and predict_visit1_dose is not None:
        ok, result = safe_model_call(
            predict_visit1_dose,
            {
                "age": age,
                "bmi": bmi,
                "amh": amh_val,
                "afc": afc_val,
                "left_follicle_sizes": left_sizes,
                "left_follicle_counts": left_counts,
                "right_follicle_sizes": right_sizes,
                "right_follicle_counts": right_counts,
                "k_neighbors": 25,
                "random_state": 42,
            },
        )
        if not ok:
            raise RuntimeError(result)
        prediction_df = result
        model_used = "visit_1"
    else:
        prediction_df = _mock_predict_visit1(
            age=age,
            bmi=bmi,
            amh=amh_val,
            afc=afc_val,
            left_counts=left_counts,
            right_counts=right_counts,
        )

    if isinstance(prediction_df, pd.DataFrame):
        extracted = parse_visit1_prediction_df(prediction_df)
    else:
        extracted = extract_prediction_fields(prediction_df)
    extracted = _clean_extracted(extracted)

    message = build_prediction_message(1, extracted)
    projection = _build_projection(left_sizes, left_counts, right_sizes, right_counts, extracted.get("duration"), 1)
    visit_data = {
        "age": age,
        "bmi": bmi,
        "amh_or_afc": {"AMH": amh_val, "AFC": afc_val},
        "left_sizes": left_sizes,
        "left_counts": left_counts,
        "right_sizes": right_sizes,
        "right_counts": right_counts,
        "dose_rFSH": extracted.get("rFSH"),
        "dose_HMG": extracted.get("HMG"),
        "duration": extracted.get("duration"),
        "cetrorelix": extracted.get("cetrorelix", False),
        "trigger_shot": extracted.get("trigger_shot", False),
        "dose_accuracy": extracted.get("dose_accuracy"),
        "duration_accuracy": extracted.get("duration_accuracy"),
    }
    return extracted, message, projection, visit_data, model_used


def run_visitn(
    visit_number: int,
    history: dict,
    age: int,
    bmi: float,
    marker_choice: str,
    amh: Optional[float],
    afc: Optional[int],
    left_text: str,
    right_text: str,
) -> Tuple[Dict[str, Any], str, Dict[str, Any], Dict[str, Any], str]:
    v1 = history.get("visit1", {})
    marker_v1 = v1.get("amh_or_afc", {}) or {}
    prev_visit = history.get(f"visit{visit_number - 1}", v1)
    prev_left_sizes = prev_visit.get("left_sizes", [])
    prev_left_counts = prev_visit.get("left_counts", [])
    prev_right_sizes = prev_visit.get("right_sizes", [])
    prev_right_counts = prev_visit.get("right_counts", [])

    curr_left_sizes, curr_left_counts = parse_follicles(left_text)
    curr_right_sizes, curr_right_counts = parse_follicles(right_text)
    amh_val, afc_val = _markers(marker_choice, amh, afc)
    if amh_val is None and marker_v1.get("AMH"):
        amh_val = float(marker_v1["AMH"])
    if afc_val is None and marker_v1.get("AFC"):
        afc_val = int(marker_v1["AFC"])

    model_used = "mock"
    if visitn_loaded and predict_visitN_dose is not None:
        ok, result = safe_model_call(
            predict_visitN_dose,
            {
                "visit_number": visit_number,
                "age": age,
                "bmi": bmi,
                "amh": amh_val,
                "afc": afc_val,
                "prev_left_sizes": prev_left_sizes,
                "prev_left_counts": prev_left_counts,
                "prev_right_sizes": prev_right_sizes,
                "prev_right_counts": prev_right_counts,
                "curr_left_sizes": curr_left_sizes,
                "curr_left_counts": curr_left_counts,
                "curr_right_sizes": curr_right_sizes,
                "curr_right_counts": curr_right_counts,
                "random_state": 42,
            },
        )
        if not ok:
            raise RuntimeError(result)
        model_used = "next_visit"
    else:
        result = _mock_predict_visitN(
            visit_number,
            prev_rFSH=prev_visit.get("dose_rFSH"),
            prev_HMG=prev_visit.get("dose_HMG"),
            duration=prev_visit.get("duration"),
        )

    extracted = _clean_extracted(parse_visitN_result(result))
    message = build_prediction_message(visit_number, extracted)
    projection = _build_projection(
        curr_left_sizes, curr_left_counts, curr_right_sizes, curr_right_counts, extracted.get("duration"), visit_number
    )
    visit_data = {
        "age": age,
        "bmi": bmi,
        "amh_or_afc": {"AMH": amh_val, "AFC": afc_val},
        "left_sizes": curr_left_sizes,
        "left_counts": curr_left_counts,
        "right_sizes": curr_right_sizes,
        "right_counts": curr_right_counts,
        "dose_rFSH": extracted.get("rFSH"),
        "dose_HMG": extracted.get("HMG"),
        "duration": extracted.get("duration"),
        "cetrorelix": extracted.get("cetrorelix", False),
        "trigger_shot": extracted.get("trigger_shot", False),
        "dose_accuracy": extracted.get("dose_accuracy"),
        "duration_accuracy": extracted.get("duration_accuracy"),
    }
    return extracted, message, projection, visit_data, model_used
