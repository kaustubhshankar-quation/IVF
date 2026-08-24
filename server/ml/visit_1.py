#!/usr/bin/env python
# coding: utf-8

# # XGboost

# In[1]:


#!/usr/bin/env python
# coding: utf-8
"""
visit_1_xgb.py

Ultra-optimised for speed while preserving public API:

Public functions:
  - predict_visit1_dose(...)
  - get_visit1_neighbours(...)

Key ideas:
  - Cache load_dataset() so heavy ETL runs once
  - Train one small RandomForest per (target, mode, hyperparams) and cache it
  - NO cross-validation (big speed gain)
  - Reuse models for all subsequent predictions (no retraining)
  - Enforce Visit-1 rule: HMG and rFSH durations = max(HMG, rFSH)
"""

import re
from functools import lru_cache
from typing import Iterable, List, Optional, Dict, Any, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

# user-provided loader; must return (model_df, ...)
from load_data import load_dataset

# -----------------------
# Tunable defaults (smaller, faster forests)
# -----------------------
DEFAULT_N_ESTIMATORS = 20        # smaller forest for speed
DEFAULT_MAX_DEPTH = 8            # shallower trees
DEFAULT_MIN_SAMPLES_LEAF = 5     # simpler splits


# -----------------------
# Cached dataset loader
# -----------------------
@lru_cache(maxsize=1)
def _cached_load_dataset():
    """
    Cache the result of load_dataset() for the process lifetime.
    Disable intermediate Excel writes for speed.
    """
    return load_dataset(save_intermediate=False)


@lru_cache(maxsize=1)
def _get_clean_df() -> pd.DataFrame:
    """
    Return a cleaned, lowercased-column version of model_df.
    Cached so we don't keep copying and reprocessing.
    """
    model_df, *_ = _cached_load_dataset()
    df = model_df.copy()
    df.columns = [c.lower() for c in df.columns]
    return df


# -----------------------
# Helpers
# -----------------------
def _weighted_mean(sizes: Optional[Iterable], counts: Optional[Iterable]) -> float:
    """Compute weighted mean; return np.nan for invalid inputs."""
    if sizes is None or counts is None:
        return np.nan
    try:
        s_list = list(sizes)
        c_list = list(counts)
    except Exception:
        return np.nan
    if len(s_list) == 0 or len(c_list) == 0 or len(s_list) != len(c_list):
        return np.nan
    try:
        s_arr = np.asarray(s_list, dtype=float)
        c_arr = np.asarray(c_list, dtype=float)
    except Exception:
        return np.nan
    total = c_arr.sum()
    if total == 0:
        return np.nan
    return float((s_arr * c_arr).sum() / total)


def _extract_numeric(x) -> float:
    """Extract numeric from messy strings (e.g. '150 IU / ml'). Return np.nan if none."""
    if pd.isna(x):
        return np.nan
    s = str(x).strip().replace(",", "")
    if s == "":
        return np.nan
    cleaned = re.sub(r"[^0-9.]+", "", s)
    # fix multiple dots
    if cleaned.count(".") > 1:
        first, rest = cleaned.split(".", 1)
        rest = rest.replace(".", "")
        cleaned = first + ("." + rest if rest else "")
    try:
        return float(cleaned) if cleaned else np.nan
    except Exception:
        return np.nan


# -----------------------
# Model training + caching (NO CV)
# -----------------------
@lru_cache(maxsize=None)
def _get_trained_model(
    target_col: str,
    mode: str,
    random_state: int,
    n_estimators: int,
    max_depth: Optional[int],
    min_samples_leaf: int,
) -> Tuple[Optional[RandomForestClassifier], Optional[float], List[str], Optional[float]]:
    """
    Train a RandomForest for a given (target, mode, hyperparams) ONCE and cache it.

    Returns:
      - model: fitted RandomForestClassifier or None if not trainable
      - const_value: if data had a single class, this is that constant (float); model will be None
      - features: list of feature names used
      - cv_acc: always None (no CV here, for speed)
    """
    df = _get_clean_df()

    # Build feature list based on mode
    features: List[str] = ["age", "bmi", "follicle_weighted_mean"]
    if mode in ("amh", "both"):
        features.append("amh")
    if mode in ("afc", "both"):
        features.append("afc")

    # Ensure feature columns exist
    for f in features:
        if f not in df.columns:
            # NOTE: this mutates the cached df once; it's fine & cheap
            df[f] = 0.0

    # Numeric features
    df[features] = df[features].apply(pd.to_numeric, errors="coerce").fillna(0.0)

    col = target_col.lower()
    if col not in df.columns:
        # Nothing to train on
        return None, None, features, None

    # Clean and numeric target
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
        # Single-class case: predict constant
        const_val = float(unique_classes[0])
        return None, const_val, features, None

    # No CV here for speed
    cv_acc: Optional[float] = None

    # Final fit on all data
    model = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        min_samples_leaf=min_samples_leaf,
        n_jobs=-1,
        random_state=random_state,
    )
    model.fit(X, y)

    return model, None, features, cv_acc


# -----------------------
# Public function: predict_visit1_dose
# -----------------------
def predict_visit1_dose(
    age: float,
    bmi: float,
    amh: Optional[float] = None,
    afc: Optional[float] = None,
    left_follicle_sizes: Optional[List[float]] = None,
    left_follicle_counts: Optional[List[float]] = None,
    right_follicle_sizes: Optional[List[float]] = None,
    right_follicle_counts: Optional[List[float]] = None,
    k_neighbors: int = 25,  # kept for backward compatibility, not used here
    random_state: int = 42,
    n_estimators: int = DEFAULT_N_ESTIMATORS,
    max_depth: Optional[int] = DEFAULT_MAX_DEPTH,
    min_samples_leaf: int = DEFAULT_MIN_SAMPLES_LEAF,
) -> pd.DataFrame:
    """
    Compute per-target predicted values.

    Returns DataFrame with columns:
      Target, Pred_value_<Mode>, Acc_<Mode> (Acc_* will be NaN because we skip CV for speed)
    """

    # decide modes based on provided markers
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

    TARGET_COLS = [
        "visit_1_hmg_dose",
        "visit_1_hmg_duration",
        "visit_1_rfsh_dose",
        "visit_1_rfsh_duration",
    ]

    # compute follicle weighted mean for patient
    left_wm = _weighted_mean(left_follicle_sizes, left_follicle_counts)
    right_wm = _weighted_mean(right_follicle_sizes, right_follicle_counts)
    follicle_weighted_mean = np.nanmean([left_wm, right_wm])

    patient_base: Dict[str, Any] = {
        "age": age,
        "bmi": bmi,
        "amh": amh if amh is not None else 0.0,
        "afc": afc if afc is not None else 0.0,
        "follicle_weighted_mean": follicle_weighted_mean if not np.isnan(follicle_weighted_mean) else 0.0,
    }

    rows: List[Dict[str, Any]] = []

    for tgt in TARGET_COLS:
        row: Dict[str, Any] = {"Target": tgt}
        for mode in modes:
            # Get (or train once) the model for this (target, mode, params)
            model, const_val, features, cv_acc = _get_trained_model(
                target_col=tgt,
                mode=mode,
                random_state=random_state,
                n_estimators=n_estimators,
                max_depth=max_depth,
                min_samples_leaf=min_samples_leaf,
            )

            # Prepare patient features
            p = {f: patient_base.get(f, 0.0) for f in features}
            patient_row = pd.DataFrame([p])
            patient_row[features] = patient_row[features].apply(pd.to_numeric, errors="coerce").fillna(0.0)

            # Predict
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
            # cv_acc is None by design (no CV), so Acc_* will be NaN
            row[acc_col] = np.nan

        rows.append(row)

    cols = ["Target"]
    for m in modes:
        cols += [f"Pred_value_{m.capitalize()}", f"Acc_{m.capitalize()}"]

    result = pd.DataFrame(rows)[cols]

    # -------------------------------------------------
    # Visit-1 clinical rule (your choice C):
    # HMG and rFSH durations should be equal and set to
    # the MAX of the two predicted durations.
    # -------------------------------------------------
    mask_hmg_dur = result["Target"] == "visit_1_hmg_duration"
    mask_rfsh_dur = result["Target"] == "visit_1_rfsh_duration"

    if mask_hmg_dur.any() and mask_rfsh_dur.any():
        for col in result.columns:
            if col.startswith("Pred_value_"):
                d_hmg = result.loc[mask_hmg_dur, col].iloc[0]
                d_rfsh = result.loc[mask_rfsh_dur, col].iloc[0]

                if pd.notna(d_hmg) and pd.notna(d_rfsh):
                    d = max(d_hmg, d_rfsh)
                    result.loc[mask_hmg_dur, col] = d
                    result.loc[mask_rfsh_dur, col] = d

    return result


# -----------------------
# Public function: get_visit1_neighbours
# -----------------------
def get_visit1_neighbours(
    age: float,
    bmi: float,
    amh: Optional[float] = None,
    afc: Optional[float] = None,
    left_follicle_sizes: Optional[List[float]] = None,
    left_follicle_counts: Optional[List[float]] = None,
    right_follicle_sizes: Optional[List[float]] = None,
    right_follicle_counts: Optional[List[float]] = None,
    n_neighbors: int = 25,
    modes: Optional[List[str]] = None,
    save_path: Optional[str] = None,
    save_format: str = "csv",
) -> pd.DataFrame:
    """
    Return historical neighbours for Visit-1 using same mode logic as predict_visit1_dose.

    Each neighbour row includes original dataset columns plus:
      - distance : Euclidean distance in standardized feature space
      - Mode     : which mode ('both','amh','afc') generated this neighbour

    Optionally saves neighbours to CSV or XLSX when save_path provided.
    """
    has_amh = amh is not None
    has_afc = afc is not None
    if modes is None:
        if has_amh and has_afc:
            mode_list = ["both", "amh", "afc"]
        elif has_amh:
            mode_list = ["amh"]
        elif has_afc:
            mode_list = ["afc"]
        else:
            mode_list = ["both", "amh", "afc"]
    else:
        mode_list = [m.lower() for m in modes]

    df_master = _get_clean_df()

    # compute patient follicle weighted mean
    left_wm = _weighted_mean(left_follicle_sizes, left_follicle_counts)
    right_wm = _weighted_mean(right_follicle_sizes, right_follicle_counts)
    fwm = np.nanmean([left_wm, right_wm])
    fwm_val = 0.0 if np.isnan(fwm) else float(fwm)

    patient_base = {
        "age": age,
        "bmi": bmi,
        "amh": amh if amh is not None else 0.0,
        "afc": afc if afc is not None else 0.0,
        "follicle_weighted_mean": fwm_val,
    }

    neighbour_frames: List[pd.DataFrame] = []

    for mode in mode_list:
        if mode not in ("both", "amh", "afc"):
            continue

        features = ["age", "bmi", "follicle_weighted_mean"]
        if mode in ("amh", "both"):
            features.append("amh")
        if mode in ("afc", "both"):
            features.append("afc")

        df_copy = df_master[features].copy()
        df_copy = df_copy.apply(pd.to_numeric, errors="coerce").fillna(0.0)

        scaler = StandardScaler().fit(df_copy.astype(float))
        X_scaled = scaler.transform(df_copy.astype(float))

        patient_vec = {f: patient_base.get(f, 0.0) for f in features}
        patient_row = pd.DataFrame([patient_vec])
        patient_row = patient_row[features].apply(pd.to_numeric, errors="coerce").fillna(0.0)
        x_new = scaler.transform(patient_row.astype(float))[0]

        distances = np.linalg.norm(X_scaled - x_new, axis=1)

        df_local = _get_clean_df().copy()
        df_local["distance"] = distances
        df_local["Mode"] = mode

        topk = df_local.sort_values("distance").head(n_neighbors).reset_index(drop=True)
        neighbour_frames.append(topk)

    neighbours = pd.concat(neighbour_frames, ignore_index=True, sort=False) if neighbour_frames else pd.DataFrame()

    if save_path and not neighbours.empty:
        try:
            if save_format.lower() in ("xlsx", "xls"):
                out_path = save_path if save_path.lower().endswith((".xlsx", ".xls")) else save_path + ".xlsx"
                neighbours.to_excel(out_path, index=False)
            else:
                out_path = save_path if save_path.lower().endswith(".csv") else save_path + ".csv"
                neighbours.to_csv(out_path, index=False)
        except Exception as e:
            print(f"[WARN] failed to save neighbours to {save_path}: {e}")

    return neighbours


# In[2]:


# neigh = get_visit1_neighbours(
#     age=31,
#     bmi=26.4,
#     amh=3.2,
#     afc=12,
#     left_follicle_sizes=[3,4,5],
#     left_follicle_counts=[2,3,1],
#     right_follicle_sizes=[4,5,6],
#     right_follicle_counts=[1,2,2],
#     save_path="visit1_neighbours",
#     save_format="xlsx"
# )

# print(neigh.head())


# In[4]:


# result = predict_visit1_dose(
#     age=31,
#     bmi=26.4,
#     afc=12,
#     left_follicle_sizes=[3,4,5],
#     left_follicle_counts=[2,3,1],
#     right_follicle_sizes=[4,5,6],
#     right_follicle_counts=[1,2,2]
# )
# print(result)


# In[ ]:




