#!/usr/bin/env python
# coding: utf-8

# # Random forest

# In[1]:


"""
next_visit.py - Fast implementation so predict_visitN_dose(...) returns a DataFrame.

Usage:
    from next_visit import predict_visitN_dose
    df_preds = predict_visitN_dose(...)

Clinical decision is available at:
    df_preds.attrs['clinical_decision']

Design:
    - Caches load_dataset(save_intermediate=False) so heavy ETL runs once
    - Trains a small RandomForest per (visit, target, mode) ONCE and caches it
    - NO accuracy computation by default (fast mode)
    - Accuracy logic (OOB) is included but COMMENTED OUT
"""

from typing import List, Optional, Dict, Any, Tuple
from functools import lru_cache
import re

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

# ---------- CONFIG ----------
K_NEIGHBOURS = 25  # reserved if you later add get_visitN_neighbours


# ---------- load dataset (user must provide) ----------
try:
    from load_data import load_dataset  # expected to return (model_df, df_final, ...)
except Exception as e:
    def load_dataset(*args, **kwargs):
        raise RuntimeError(
            "load_dataset() not found. Provide load_dataset() that returns (model_df, ...)"
        ) from e


# ---------- CACHED DATASET ----------
@lru_cache(maxsize=1)
def _cached_load_dataset():
    """
    Cache the result of load_dataset() for the process lifetime.

    VERY IMPORTANT: call with save_intermediate=False to avoid slow Excel writes.
    """
    try:
        return load_dataset(save_intermediate=False)
    except TypeError:
        # fallback if your load_dataset doesn't support save_intermediate
        return load_dataset()


@lru_cache(maxsize=1)
def _get_clean_df() -> pd.DataFrame:
    """
    Return a cleaned, lowercased-column version of model_df.
    Cached so we don't keep re-running ETL or re-lowering columns.
    """
    model_df, *_ = _cached_load_dataset()
    df = model_df.copy()
    df.columns = [c.lower() for c in df.columns]
    return df


# ---------- Helpers ----------
def expand_sizes_by_counts(sizes: Optional[List[float]], counts: Optional[List[int]]) -> List[float]:
    if not sizes:
        return []
    out: List[float] = []
    counts = counts or []
    for i, s in enumerate(sizes):
        try:
            size_val = float(s)
        except Exception:
            continue
        try:
            c = int(counts[i]) if i < len(counts) else 1
        except Exception:
            c = 1
        if c <= 0:
            c = 1
        out.extend([size_val] * c)
    return out


def _weighted_mean(sizes: Optional[List[float]], counts: Optional[List[float]]) -> float:
    if sizes is None or counts is None:
        return np.nan
    try:
        s = [float(x) for x in sizes]
        c = [float(x) for x in counts]
    except Exception:
        return np.nan
    if len(s) == 0 or len(c) == 0 or len(s) != len(c):
        return np.nan
    total = sum(c)
    if total == 0:
        return np.nan
    return float(sum(si * ci for si, ci in zip(s, c)) / total)


def _extract_numeric(x) -> float:
    if pd.isna(x):
        return np.nan
    s = str(x).strip().replace(",", "")
    if s == "":
        return np.nan
    cleaned = re.sub(r"[^0-9.]+", "", s)
    # handle multiple dots: keep first, remove later ones
    if cleaned.count(".") > 1:
        first, rest = cleaned.split(".", 1)
        rest = rest.replace(".", "")
        cleaned = first + ("." + rest if rest else "")
    try:
        return float(cleaned) if cleaned else np.nan
    except Exception:
        return np.nan


# ---------- MODEL TRAINING + CACHING ----------
@lru_cache(maxsize=None)
def _get_trained_model(
    visit_number: int,
    target_col: str,
    mode: str,
    random_state: int,
    n_estimators: int = 15,
    max_depth: Optional[int] = 6,
    min_samples_leaf: int = 8,
) -> Tuple[Optional[RandomForestClassifier], Optional[float], List[str], Optional[float]]:
    """
    Train a RandomForest for a given (visit, target, mode, hyperparams) ONCE and cache it.

    Returns:
      - model: fitted RandomForestClassifier or None if not trainable
      - const_value: if data had a single class, this is that constant (float); model will be None
      - features: list of feature names used
      - acc: accuracy metric (currently None, see commented OOB block)
    """
    base_df = _get_clean_df()
    df = base_df.copy()  # copy so we can safely mutate target column

    # Feature list must match what predict_visitN_dose uses
    features: List[str] = [
        "age",
        "bmi",
        "follicle_weighted_mean",
        "left_wm",
        "right_wm",
        "wm_asymmetry",
    ]
    if mode in ("amh", "both"):
        features.append("amh")
    if mode in ("afc", "both"):
        features.append("afc")

    # Ensure feature columns exist
    for f in features:
        if f not in df.columns:
            df[f] = 0.0

    # Numeric features
    df[features] = df[features].apply(pd.to_numeric, errors="coerce").fillna(0.0)

    col = target_col.lower()
    if col not in df.columns:
        return None, None, features, None

    # Clean + numeric target
    df[col] = df[col].apply(_extract_numeric)
    df[col] = pd.to_numeric(df[col], errors="coerce")

    mask = ~df[col].isna()
    if mask.sum() == 0:
        return None, None, features, None

    X = df.loc[mask, features].astype(float).values
    y = df.loc[mask, col].round().astype(int).values

    if len(y) == 0:
        return None, None, features, None

    unique_classes = np.unique(y)
    if len(unique_classes) < 2:
        # Single-class case: predict constant only
        const_val = float(unique_classes[0])
        return None, const_val, features, None

    # ------------------------------------
    # OPTIONAL: enable OOB accuracy here
    # ------------------------------------
    # model = RandomForestClassifier(
    #     n_estimators=n_estimators,
    #     max_depth=max_depth,
    #     min_samples_leaf=min_samples_leaf,
    #     n_jobs=-1,
    #     random_state=random_state,
    #     oob_score=True,
    #     bootstrap=True,
    # )
    # model.fit(X, y)
    #
    # acc = None
    # try:
    #     if hasattr(model, "oob_score_") and model.oob_score_ is not None:
    #         acc = float(model.oob_score_ * 100.0)
    # except Exception:
    #     acc = None
    #
    # return model, None, features, acc
    #
    # If you un-comment this block, also comment out the FAST PATH below.

    # -------------------------
    # FAST PATH: no accuracy
    # -------------------------
    model = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        min_samples_leaf=min_samples_leaf,
        n_jobs=-1,
        random_state=random_state,
    )
    model.fit(X, y)

    acc = None  # no accuracy in fast mode
    return model, None, features, acc


# ---------- Clinical rules (cetrorelix) ----------
def nested_decision_logic(expanded_sizes: List[float]) -> Dict[str, Any]:
    """
    Simple antagonist / trigger logic:

    - If ≥80% follicles are >=16 mm:
        -> 'trigger', stop stimulation, no next scan
    - Else if any follicle >=12 mm:
        -> start cetrorelix 0.25 mg, continue stimulation, next scan
    - Else (all <12 mm):
        -> no cetrorelix, continue stimulation, next scan
    """
    out = {
        'cetrorelix': None,
        'continue_rfsh_hmg': True,
        'next_scan_needed': True,
        'reason': '',
        'total_follicles': 0,
        'count_ge_12': 0,
        'count_ge_16': 0,
        'pct_ge_16': 0.0,
    }

    if not expanded_sizes:
        out['reason'] = 'No follicles provided'
        return out

    sizes = [float(s) for s in expanded_sizes if s is not None]
    total = len(sizes)
    if total == 0:
        out['reason'] = 'No valid follicle sizes'
        return out

    count_ge16 = sum(1 for s in sizes if s >= 16)
    count_ge12 = sum(1 for s in sizes if s >= 12)
    pct_ge16 = count_ge16 / total

    out.update({
        'total_follicles': total,
        'count_ge_12': count_ge12,
        'count_ge_16': count_ge16,
        'pct_ge_16': round(pct_ge16, 3),
    })

    # 1) Trigger rule
    if pct_ge16 >= 0.8:
        out.update({
            'cetrorelix': 'trigger',
            'continue_rfsh_hmg': False,
            'next_scan_needed': False,
            'reason': f'{pct_ge16*100:.1f}% follicles >=16 mm -> trigger'
        })
        return out

    # 2) Start cetrorelix if any follicle >=12
    if count_ge12 >= 1:
        out.update({
            'cetrorelix': '0.25 mg',
            'continue_rfsh_hmg': True,
            'next_scan_needed': True,
            'reason': 'At least one follicle >=12 mm -> start cetrorelix'
        })
        return out

    # 3) All <12 -> no cetrorelix
    if all(s < 12 for s in sizes):
        out.update({
            'cetrorelix': None,
            'continue_rfsh_hmg': True,
            'next_scan_needed': True,
            'reason': 'All follicles <12 mm -> No cetrorelix'
        })
        return out

    out['reason'] = 'Mixed sizes (fallback)'
    return out


# ---------- predict_visitN_dose (returns DataFrame with clinical decision in .attrs) ----------
def predict_visitN_dose(
    visit_number: int,
    age: float,
    bmi: float,
    amh: Optional[float] = None,
    afc: Optional[float] = None,
    prev_left_sizes: Optional[List[float]] = None,
    prev_left_counts: Optional[List[int]] = None,
    prev_right_sizes: Optional[List[float]] = None,
    prev_right_counts: Optional[List[int]] = None,
    curr_left_sizes: Optional[List[float]] = None,
    curr_left_counts: Optional[List[int]] = None,
    curr_right_sizes: Optional[List[float]] = None,
    curr_right_counts: Optional[List[int]] = None,
    random_state: int = 42,
) -> pd.DataFrame:
    """
    Returns:
        pandas.DataFrame with columns: Target, Pred_value_<Mode>, Acc_<Mode> ...

    NOTE:
      - Acc_<Mode> columns are NaN in fast mode.
      - To enable accuracy, turn it on in _get_trained_model and uncomment
        the marked line below.

    Clinical decision attached as df.attrs['clinical_decision'] (dict).
    """
    if visit_number < 1:
        raise ValueError("visit_number must be >= 1")

    TARGET_COLS = [
        f"visit_{visit_number}_hmg_dose",
        f"visit_{visit_number}_hmg_duration",
        f"visit_{visit_number}_rfsh_dose",
        f"visit_{visit_number}_rfsh_duration",
    ]

    # Ensure dataset is loaded once
    _ = _get_clean_df()

    # ----- follicle weighted means (current > previous) -----
    left_curr_wm = _weighted_mean(curr_left_sizes, curr_left_counts) if curr_left_sizes is not None else np.nan
    right_curr_wm = _weighted_mean(curr_right_sizes, curr_right_counts) if curr_right_sizes is not None else np.nan
    left_prev_wm = _weighted_mean(prev_left_sizes, prev_left_counts) if prev_left_sizes is not None else np.nan
    right_prev_wm = _weighted_mean(prev_right_sizes, prev_right_counts) if prev_right_sizes is not None else np.nan

    left_wm = left_curr_wm if not np.isnan(left_curr_wm) else left_prev_wm
    right_wm = right_curr_wm if not np.isnan(right_curr_wm) else right_prev_wm

    wm_vals = [v for v in [left_wm, right_wm] if not np.isnan(v)]
    follicle_weighted_mean = float(np.mean(wm_vals)) if wm_vals else 0.0

    asym = 0.0
    if not np.isnan(left_wm) and not np.isnan(right_wm):
        asym = float(left_wm - right_wm)

    patient_dict = {
        "age": age,
        "bmi": bmi,
        "amh": amh if amh is not None else 0.0,
        "afc": afc if afc is not None else 0.0,
        "follicle_weighted_mean": follicle_weighted_mean,
        "left_wm": 0.0 if np.isnan(left_wm) else left_wm,
        "right_wm": 0.0 if np.isnan(right_wm) else right_wm,
        "wm_asymmetry": asym,
    }

    has_amh = amh is not None
    has_afc = afc is not None
    if has_amh and has_afc:
        modes = ["both", "amh", "afc"]
    elif has_amh:
        modes = ["amh"]
    elif has_afc:
        modes = ["afc"]
    else:
        modes = ["both", "amh", "afc"]

    rows: List[Dict[str, Any]] = []

    for tgt in TARGET_COLS:
        row: Dict[str, Any] = {"Target": tgt}
        for mode in modes:
            # Get (or train once) the model for this (visit, target, mode, params)
            model, const_val, features, acc = _get_trained_model(
                visit_number=visit_number,
                target_col=tgt,
                mode=mode,
                random_state=random_state,
            )

            # Prepare patient features (must match features used in training)
            p = {f: patient_dict.get(f, 0.0) for f in features}
            patient_row = pd.DataFrame([p])
            patient_row[features] = patient_row[features].apply(pd.to_numeric, errors="coerce").fillna(0.0)

            pred_val: float = np.nan
            try:
                if const_val is not None:
                    pred_val = float(const_val)
                elif model is not None:
                    pred_raw = model.predict(patient_row[features].values)[0]
                    pred_val = float(pred_raw)
            except Exception:
                pred_val = np.nan

            pred_col = f"Pred_value_{mode.capitalize()}"
            acc_col = f"Acc_{mode.capitalize()}"

            row[pred_col] = pred_val

            # OPTIONAL: show accuracy (if enabled in _get_trained_model)
            # row[acc_col] = np.nan if acc is None else round(acc, 2)

            # FAST MODE: no accuracy shown
            row[acc_col] = np.nan

        rows.append(row)

    cols = ["Target"]
    for m in modes:
        cols += [f"Pred_value_{m.capitalize()}", f"Acc_{m.capitalize()}"]
    preds_df = pd.DataFrame(rows)[cols]

    # ----- clinical decision from expanded current sizes -----
    expanded_curr: List[float] = []
    expanded_curr.extend(expand_sizes_by_counts(curr_left_sizes, curr_left_counts))
    expanded_curr.extend(expand_sizes_by_counts(curr_right_sizes, curr_right_counts))
    clinical_decision = nested_decision_logic(expanded_curr)

    preds_df.attrs['clinical_decision'] = clinical_decision
    return preds_df


# ---------- small convenience wrapper ----------
def get_clinical_decision_from_sizes(
    curr_left_sizes: Optional[List[float]] = None,
    curr_left_counts: Optional[List[int]] = None,
    curr_right_sizes: Optional[List[float]] = None,
    curr_right_counts: Optional[List[int]] = None,
) -> Dict[str, Any]:
    expanded: List[float] = []
    expanded.extend(expand_sizes_by_counts(curr_left_sizes, curr_left_counts))
    expanded.extend(expand_sizes_by_counts(curr_right_sizes, curr_right_counts))
    return nested_decision_logic(expanded)


# In[2]:


# # example: Visit 2 model predictions
# df_preds = predict_visitN_dose(
#     visit_number=5,
#     age=33,
#     bmi=24.5,
#     amh=2.8,
#     afc=10,
#     prev_left_sizes=[8.0, 7.5], prev_left_counts=[1,1],
#     prev_right_sizes=[6.0], prev_right_counts=[1],
#     curr_left_sizes=[19, 16.0], curr_left_counts=[1,1],
#     curr_right_sizes=[17.0], curr_right_counts=[1],
# )
# print(df_preds)


# In[3]:


# neigh = get_visitN_neighbours(
#     visit_number=2,
#     age=33,
#     bmi=24.5,
#     amh=2.8,
#     afc=10,
#     curr_left_sizes=[11.5,9.0], curr_left_counts=[1,1],
#     curr_right_sizes=[7.0], curr_right_counts=[1],
#     save_path="visit2_neighbours",
#     save_format="xlsx"     # ← THIS IS REQUIRED
# )


# In[6]:


# # example: Visit 2 model predictions
# df_preds = predict_visitN_dose(
#     visit_number=5,
#     age=33,
#     bmi=24.5,
#     amh=2.8,
#     afc=10,
#     prev_left_sizes=[8.0, 7.5], prev_left_counts=[1,1],
#     prev_right_sizes=[6.0], prev_right_counts=[1],
#     curr_left_sizes=[14, 15.0], curr_left_counts=[1,1],
#     curr_right_sizes=[16.0], curr_right_counts=[1],
# )
# print(df_preds)


# In[ ]:





# In[ ]:





# In[ ]:





# In[ ]:




