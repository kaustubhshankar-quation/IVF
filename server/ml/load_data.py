#!/usr/bin/env python
# coding: utf-8

# # working  perfect

# In[1]:


import sys
print(sys.executable)


# In[2]:


#!/usr/bin/env python
# coding: utf-8
"""
load_dataset.py

Robust single-file implementation of your notebook ETL,
with FAST disk caching via parquet.

Function: load_dataset(...)
Returns: model_df, df_final, df_dose_wide_v2, df_follicle_final, df_summary
"""

from functools import lru_cache
from pathlib import Path
import time
import sys
import re
import ast
from typing import Tuple

import numpy as np
import pandas as pd
from openpyxl import load_workbook


def _weighted_mean_from_lists(sizes, counts):
    """Compute weighted mean given two Python lists (sizes, counts)."""
    try:
        if not sizes or not counts:
            return np.nan
        sizes = np.asarray(sizes, dtype=float)
        counts = np.asarray(counts, dtype=float)
        if sizes.size == 0 or counts.size == 0 or sizes.size != counts.size:
            return np.nan
        tot = counts.sum()
        if tot == 0:
            return np.nan
        return float((sizes * counts).sum() / tot)
    except Exception:
        return np.nan


def _safe_to_list(x):
    """Convert a possibly-string or list-like value into a list of floats (best-effort)."""
    if isinstance(x, (list, tuple, np.ndarray)):
        try:
            return [float(i) for i in list(x)]
        except Exception:
            return list(x)
    sx = str(x)
    # try literal_eval (e.g. "[1,2,3]")
    try:
        val = ast.literal_eval(sx)
        if isinstance(val, (list, tuple)):
            return [float(i) for i in val]
    except Exception:
        pass
    # fallback: extract numbers
    nums = re.findall(r"-?\d+\.?\d*", sx)
    if nums:
        return [float(n) for n in nums]
    return []


def _flatten_list_of_lists(lol):
    out = []
    for item in lol:
        if isinstance(item, (list, tuple, np.ndarray)):
            out.extend(list(item))
        else:
            out.append(item)
    out2 = []
    for v in out:
        try:
            out2.append(float(v))
        except Exception:
            pass
    return out2


@lru_cache(maxsize=1)
def load_dataset(
    follicle_path: str = "follicle_data.xlsx",
    dose_path: str = "dose_data.xlsx",
    patient_path: str ="patient_details.xlsx",
    save_folder: str = ".",
    use_cache: bool = True,
    save_cache: bool = True,
     save_intermediate: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Load & process follicle, dose and patient files; return:
      model_df, df_final, df_dose_wide_v2, df_follicle_final, df_summary

    Fast vs slow:
      - If use_cache=True and cache files exist -> load from parquet (FAST, <~5s)
      - Otherwise -> run full ETL (SLOW, ~1min) and optionally save parquet cache
    """
    t0 = time.perf_counter()
    print("load_dataset:", sys.version.splitlines()[0])

    save_folder = Path(save_folder)
    save_folder.mkdir(parents=True, exist_ok=True)

    # ------------ cache paths ------------
    cache_model = save_folder / "model_df_cache.parquet"
    cache_final = save_folder / "df_final_cache.parquet"
    cache_dose_wide = save_folder / "df_dose_wide_v2_cache.parquet"
    cache_foll = save_folder / "df_follicle_final_cache.parquet"
    cache_summary = save_folder / "df_summary_cache.parquet"

    # ------------ FAST PATH: read cache if available ------------
    if use_cache and cache_model.exists():
        try:
            model_df = pd.read_parquet(cache_model)
            df_final = pd.read_parquet(cache_final) if cache_final.exists() else pd.DataFrame()
            df_dose_wide_v2 = pd.read_parquet(cache_dose_wide) if cache_dose_wide.exists() else pd.DataFrame()
            df_follicle_final = pd.read_parquet(cache_foll) if cache_foll.exists() else pd.DataFrame()
            df_summary = pd.read_parquet(cache_summary) if cache_summary.exists() else pd.DataFrame()

            t1 = time.perf_counter()
            print(f"Loaded from cache: model_rows={len(model_df)} (t={t1 - t0:.2f}s)")
            return model_df, df_final, df_dose_wide_v2, df_follicle_final, df_summary
        except Exception as e:
            print(f"[WARN] Failed to load parquet cache, falling back to full ETL: {e}")

    # ------------ SLOW PATH: full ETL ------------
    # 1) Follicle processing
    try:
        try:
            df_fol_raw = pd.read_excel(follicle_path, engine="openpyxl")
        except Exception:
            wb = load_workbook(follicle_path, data_only=True)
            sheet = wb[wb.sheetnames[0]]
            rows = list(sheet.values)
            df_fol_raw = pd.DataFrame(rows)
            df_fol_raw.columns = df_fol_raw.iloc[0]
            df_fol_raw = df_fol_raw.iloc[1:, :].reset_index(drop=True)
    except Exception as e:
        raise RuntimeError(f"Failed to read follicle file '{follicle_path}': {e}")

    df_fol_raw = df_fol_raw.loc[:, ~df_fol_raw.columns.duplicated()].copy()
    df_fol_raw = df_fol_raw.dropna(axis=1, how="all")
    df_fol_raw.columns = [str(c).strip() for c in df_fol_raw.columns]

    expected_keys = [
        "UHID", "FollicleScanId", "ScanNumber", "ScanDate",
        "ScanTime", "TreatmentCycleId", "TreatmentCycleRef"
    ]
    lc_map = {c.lower(): c for c in df_fol_raw.columns}
    for k in expected_keys:
        if k not in df_fol_raw.columns and k.lower() in lc_map:
            df_fol_raw = df_fol_raw.rename(columns={lc_map[k.lower()]: k})

    missing = [k for k in expected_keys if k not in df_fol_raw.columns]
    if missing:
        raise ValueError(f"Follicle file missing expected columns: {missing}")

    for col in ["OvarySide", "FollicleSize", "FollicleCount"]:
        if col not in df_fol_raw.columns:
            df_fol_raw[col] = np.nan

    if "ScanDate" in df_fol_raw.columns:
        df_fol_raw["ScanDate"] = pd.to_datetime(df_fol_raw["ScanDate"], errors="coerce")

    fol_records = []
    groupby_obj = df_fol_raw.groupby(expected_keys, sort=False)
    for keys, grp in groupby_obj:
        rec = dict(zip(expected_keys, keys))

        left_sizes_list = grp.loc[
            grp["OvarySide"].astype(str).str.lower() == "left", "FollicleSize"
        ].apply(_safe_to_list).tolist()
        left_counts_list = grp.loc[
            grp["OvarySide"].astype(str).str.lower() == "left", "FollicleCount"
        ].apply(_safe_to_list).tolist()
        right_sizes_list = grp.loc[
            grp["OvarySide"].astype(str).str.lower() == "right", "FollicleSize"
        ].apply(_safe_to_list).tolist()
        right_counts_list = grp.loc[
            grp["OvarySide"].astype(str).str.lower() == "right", "FollicleCount"
        ].apply(_safe_to_list).tolist()

        rec["Left_FollicleSize"] = _flatten_list_of_lists(left_sizes_list)
        rec["Left_FollicleCount_list"] = _flatten_list_of_lists(left_counts_list)
        rec["Right_FollicleSize"] = _flatten_list_of_lists(right_sizes_list)
        rec["Right_FollicleCount_list"] = _flatten_list_of_lists(right_counts_list)
        rec["ScanDate"] = grp["ScanDate"].iloc[0] if "ScanDate" in grp else pd.NaT
        rec["ScanTime"] = grp["ScanTime"].iloc[0] if "ScanTime" in grp else None

        fol_records.append(rec)

    df_fol_agg = pd.DataFrame(fol_records) if fol_records else pd.DataFrame(
        columns=expected_keys + [
            "Left_FollicleSize", "Left_FollicleCount_list",
            "Right_FollicleSize", "Right_FollicleCount_list",
            "ScanDate", "ScanTime",
        ]
    )

    left_wm = df_fol_agg.apply(
        lambda r: _weighted_mean_from_lists(r.get("Left_FollicleSize", []),
                                            r.get("Left_FollicleCount_list", [])),
        axis=1,
    )
    right_wm = df_fol_agg.apply(
        lambda r: _weighted_mean_from_lists(r.get("Right_FollicleSize", []),
                                            r.get("Right_FollicleCount_list", [])),
        axis=1,
    )
    df_fol_agg["follicle_weighted_mean"] = pd.to_numeric(
        pd.concat([left_wm, right_wm], axis=1).mean(axis=1), errors="coerce"
    )

    if "TreatmentCycleId" in df_fol_agg.columns and "ScanDate" in df_fol_agg.columns:
        df_fol_agg = df_fol_agg.sort_values(["TreatmentCycleId", "ScanDate"]).reset_index(drop=True)
        df_fol_agg["growth_rate"] = df_fol_agg.groupby("TreatmentCycleId")["follicle_weighted_mean"].diff()
    else:
        df_fol_agg["growth_rate"] = np.nan

    df_follicle_final = df_fol_agg.loc[:, ~df_fol_agg.columns.duplicated()].copy()

    if save_intermediate:
        follicle_save = save_folder / "modified_follicle_data_10NOV_opt.xlsx"
        try:
            df_follicle_final.to_excel(follicle_save, index=False)
        except Exception:
            pass

    # 2) Dose processing
    try:
        df_dose = pd.read_excel(dose_path, engine="openpyxl")
    except Exception as e:
        raise RuntimeError(f"Failed to read dose file '{dose_path}': {e}")

    df_dose.columns = [str(c).strip() for c in df_dose.columns]
    df_dose = df_dose.copy()

    if "FromDate" in df_dose.columns:
        df_dose["FromDate"] = pd.to_datetime(df_dose["FromDate"], errors="coerce")
    else:
        df_dose["FromDate"] = pd.NaT

    if "DosageName" not in df_dose.columns:
        df_dose["DosageName"] = np.nan

    def _single_value_from_container(x):
        try:
            if isinstance(x, (list, tuple, np.ndarray)):
                for el in x:
                    if el is None:
                        continue
                    if isinstance(el, (int, float, np.integer, np.floating, np.number)):
                        return float(el)
                    s = str(el)
                    if re.search(r"\d", s):
                        return s
                for el in x:
                    if el is not None:
                        return str(el)
                return np.nan
        except Exception:
            return np.nan

    def _extract_med_vol_super_safe(x):
        try:
            if x is None or (isinstance(x, float) and np.isnan(x)):
                return np.nan
            if isinstance(x, (int, float, np.integer, np.floating, np.number)):
                return float(x)
            if isinstance(x, (list, tuple, np.ndarray)):
                val = _single_value_from_container(x)
                if isinstance(val, (int, float, np.number)):
                    return float(val)
                s = str(val)
            elif isinstance(x, dict):
                for candidate in ("dose", "Dosage", "value", "amount", "volume"):
                    if candidate in x:
                        return _extract_med_vol_super_safe(x[candidate])
                s = str(x)
            elif isinstance(x, (bytes, bytearray)):
                try:
                    s = x.decode("utf-8", errors="ignore")
                except Exception:
                    s = str(x)
            else:
                s = str(x)

            s = s.replace(u"\u00A0", " ").strip()
            m = re.search(r"(\d+\.?\d*)", s)
            if m:
                try:
                    return float(m.group(1))
                except Exception:
                    return np.nan
            return np.nan
        except Exception:
            return np.nan

    df_dose["med_vol"] = df_dose["DosageName"].apply(_extract_med_vol_super_safe)
    df_dose["med_vol"] = pd.to_numeric(df_dose["med_vol"], errors="coerce")

    if "GenericName" not in df_dose.columns:
        df_dose["GenericName"] = ""

    g = df_dose["GenericName"].fillna("").astype(str).str.replace(u"\u00A0", " ").str.strip()
    df_dose["GenericName_norm"] = np.where(
        g.str.contains(r"rfsh", case=False, na=False), "rFSH",
        np.where(g.str.contains(r"hmg", case=False, na=False), "HMG", g)
    )
    df_dose.loc[df_dose["GenericName_norm"].astype(str).str.strip() == "", "GenericName_norm"] = np.nan

    if "DurationName" in df_dose.columns:
        df_dose["Duration"] = df_dose["DurationName"].astype(str).str.extract(r"(\d+)")[0]
        df_dose["Duration"] = pd.to_numeric(df_dose["Duration"], errors="coerce").fillna(0).astype(int)
    else:
        df_dose["Duration"] = 0

    if "TreatmentCycleId" not in df_dose.columns:
        df_dose["TreatmentCycleId"] = np.nan

    # days calculation (vectorised)
    df_dose = df_dose.sort_values(["TreatmentCycleId", "FromDate"]).reset_index(drop=True)
    tmp = (
        df_dose[["TreatmentCycleId", "FromDate", "Duration"]]
        .drop_duplicates(["TreatmentCycleId", "FromDate"])
        .sort_values(["TreatmentCycleId", "FromDate"])
    )
    tmp["day_start"] = (
        tmp.groupby("TreatmentCycleId")["Duration"]
        .shift(fill_value=0)
        .cumsum()
        .astype(int)
        + 1
    )
    df_dose = df_dose.merge(
        tmp[["TreatmentCycleId", "FromDate", "day_start"]],
        on=["TreatmentCycleId", "FromDate"],
        how="left",
    )
    df_dose["days"] = pd.to_numeric(df_dose["day_start"], errors="coerce").fillna(0).astype(int)
    df_dose.drop(columns=["day_start"], inplace=True)

    if all(c in df_dose.columns for c in ["UHID", "TreatmentCycleId"]):
        df_dose["visit"] = (
            df_dose.groupby(["UHID", "TreatmentCycleId"])["days"]
            .rank(method="dense", ascending=True)
            .astype(int)
        )
    else:
        df_dose["visit"] = 1

    agg = df_dose.groupby(
        ["UHID", "TreatmentCycleId", "visit", "GenericName_norm"], dropna=False
    ).agg(
        med_vol_sum=("med_vol", "sum"),
        duration_name=("DurationName", "first"),
        days_sum=("days", "first"),
    ).reset_index()

    def make_col_name(visit, generic, kind):
        gen = str(generic).lower() if pd.notna(generic) and str(generic).strip().lower() != "nan" else "other"
        if "rfsh" in gen:
            g = "rfsh"
        elif "hmg" in gen:
            g = "hmg"
        else:
            g = re.sub(r"\W+", "_", gen)
        return f"visit_{visit}_{g}_{kind}"

    records = []
    for _, row in agg.iterrows():
        rec = {"UHID": row["UHID"], "TreatmentCycleId": row["TreatmentCycleId"]}
        visit_num = int(row["visit"]) if not pd.isna(row["visit"]) else 0
        gen = row["GenericName_norm"]
        if visit_num > 0:
            dose_col = make_col_name(visit_num, gen, "dose")
            dur_col = make_col_name(visit_num, gen, "duration")
            rec[dose_col] = row["med_vol_sum"]
            rec[dur_col] = row["duration_name"]
        records.append(rec)

    if records:
        df_visit_summary = pd.DataFrame(records)
        df_visit_summary = df_visit_summary.groupby(
            ["UHID", "TreatmentCycleId"], as_index=False
        ).agg(lambda s: s.dropna().iloc[0] if any(~s.isna()) else np.nan)
    else:
        df_visit_summary = pd.DataFrame(columns=["UHID", "TreatmentCycleId"])

    df_final = pd.merge(df_dose, df_visit_summary, on=["UHID", "TreatmentCycleId"], how="left")

    # 3) Build df_dose_wide_v2 and merge with patient summary
    try:
        df_summary = pd.read_excel(patient_path, engine="openpyxl")
    except Exception:
        df_summary = pd.DataFrame()

    key_col = "Treatment Cycle Reference Number__norm_for_match"
    if key_col not in df_dose.columns:
        candidates = [
            c for c in df_dose.columns
            if c.lower().replace(" ", "").replace("_", "") ==
               key_col.lower().replace(" ", "").replace("_", "")
        ]
        if candidates:
            df_dose = df_dose.rename(columns={candidates[0]: key_col})
        else:
            df_dose[key_col] = np.nan

    cycles = []
    for cycle_key, grp in df_dose.groupby(key_col, sort=False):
        t_cycle_id = grp["TreatmentCycleId"].dropna().iloc[0] if "TreatmentCycleId" in grp.columns and not grp["TreatmentCycleId"].dropna().empty else np.nan
        uhid = grp["UHID"].dropna().iloc[0] if "UHID" in grp.columns and not grp["UHID"].dropna().empty else np.nan
        entry = {key_col: cycle_key, "TreatmentCycleId": t_cycle_id, "UHID": uhid}
        unique_visits = sorted(grp["visit"].dropna().unique())
        gen_series_safe = grp["GenericName_norm"].fillna("").astype(str)
        for vnum in unique_visits:
            v = int(vnum)
            rfsh_row = grp[(grp["visit"] == v) & gen_series_safe.str.contains("rFSH", case=False, na=False)]
            if not rfsh_row.empty:
                entry[f"visit_{v}_rfsh_duration"] = rfsh_row["DurationName"].iloc[0]
                mv = rfsh_row["med_vol"].dropna()
                if not mv.empty:
                    entry[f"visit_{v}_rfsh_dose"] = float(mv.iloc[0])
            hmg_row = grp[(grp["visit"] == v) & gen_series_safe.str.contains("hmg", case=False, na=False)]
            if not hmg_row.empty:
                entry[f"visit_{v}_hmg_duration"] = hmg_row["DurationName"].iloc[0]
                mv = hmg_row["med_vol"].dropna()
                if not mv.empty:
                    entry[f"visit_{v}_hmg_dose"] = float(mv.iloc[0])
        cycles.append(entry)

    df_dose_wide_v2 = pd.DataFrame(cycles)

    if save_intermediate:
        dose_save = save_folder / "Dose_data_frame_10nov_opt.xlsx"
        try:
            df_dose_wide_v2.to_excel(dose_save, index=False)
        except Exception:
            pass

    if not df_summary.empty and key_col in df_summary.columns:
        fin_df = df_summary.merge(df_dose_wide_v2, on=key_col, how="left")
    else:
        if "TreatmentCycleId" in df_summary.columns:
            fin_df = df_summary.merge(df_dose_wide_v2, on="TreatmentCycleId", how="left")
        else:
            fin_df = df_dose_wide_v2.copy()

    model_df = fin_df.copy()

    # merge follicle features into model_df
    if "TreatmentCycleId" in model_df.columns and "TreatmentCycleId" in df_follicle_final.columns:
        merged_df = pd.merge(model_df, df_follicle_final, on="TreatmentCycleId", how="left")
    else:
        merged_df = model_df.copy()
    model_df = merged_df.copy()

    # cleanup UHID duplicates
    uhid_cols = [c for c in model_df.columns if c.startswith("UHID")]
    if len(uhid_cols) > 1:
        if "UHID_x" in model_df.columns:
            if "UHID_y" in model_df.columns:
                model_df = model_df.drop(columns=["UHID_y"])
            model_df = model_df.rename(columns={"UHID_x": "UHID"})
        else:
            keep = uhid_cols[0]
            drops = [c for c in uhid_cols if c != keep]
            model_df = model_df.drop(columns=drops)
            model_df = model_df.rename(columns={keep: "UHID"})

    if "Patient Age" in model_df.columns:
        model_df = model_df.rename(columns={"Patient Age": "Age"})

    visit_cols = [c for c in model_df.columns if re.match(r"visit_\d+_.*_(dose|duration)", c)]
    for col in visit_cols:
        try:
            model_df[col] = pd.to_numeric(
                model_df[col].astype(str).str.extract(r"(\d+\.?\d*)")[0],
                errors="coerce",
            )
        except Exception:
            model_df[col] = pd.to_numeric(model_df[col], errors="coerce")

    if "MII RATE" in model_df.columns:
        try:
            model_df = model_df[pd.to_numeric(model_df["MII RATE"], errors="coerce") > 0.60].reset_index(drop=True)
        except Exception:
            pass

    # >>> VERY IMPORTANT: ensure unique columns before saving parquet <<<
    model_df_cache = model_df.loc[:, ~model_df.columns.duplicated()].copy()
    df_final_cache = df_final.loc[:, ~df_final.columns.duplicated()].copy()
    df_dose_wide_cache = df_dose_wide_v2.loc[:, ~df_dose_wide_v2.columns.duplicated()].copy()
    df_foll_cache = df_follicle_final.loc[:, ~df_follicle_final.columns.duplicated()].copy()
    df_summary_cache = df_summary.loc[:, ~df_summary.columns.duplicated()].copy()

    if save_intermediate:
        model_save = save_folder / "model_df_10nov_opt.xlsx"
        try:
            model_df.to_excel(model_save, index=False)
        except Exception:
            pass

    # save parquet cache for next time
    if save_cache:
        try:
            model_df_cache.to_parquet(cache_model, index=False)
            df_final_cache.to_parquet(cache_final, index=False)
            df_dose_wide_cache.to_parquet(cache_dose_wide, index=False)
            df_foll_cache.to_parquet(cache_foll, index=False)
            df_summary_cache.to_parquet(cache_summary, index=False)
            print(f"Saved parquet cache to {save_folder}")
        except Exception as e:
            print(f"[WARN] Failed to save parquet cache: {e}")

    t1 = time.perf_counter()
    print(
        f"Loaded (full ETL): follicle_rows={len(df_follicle_final)} "
        f"dose_rows={len(df_dose)} patient_rows={len(df_summary)} "
        f"-> model_rows={len(model_df)} (t={t1 - t0:.2f}s)"
    )

    return model_df, df_final, df_dose_wide_v2, df_follicle_final, df_summary


# In[4]:


# if __name__ == "__main__":
#     # quick demo (no save when save_intermediate=False)
#     model_df, df_final, df_dose_wide_v2, df_follicle_final, df_summary = load_dataset(save_intermediate=False)
#     print("Return shapes:", {"model_df": model_df.shape, "df_final": df_final.shape, "df_dose_wide_v2": df_dose_wide_v2.shape, "df_follicle_final": df_follicle_final.shape, "df_summary": df_summary.shape})


# In[ ]:




