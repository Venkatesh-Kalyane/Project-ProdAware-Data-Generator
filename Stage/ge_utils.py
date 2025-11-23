import pandas as pd
import numpy as np
from typing import Dict, Any, List, Union


def _validate_column_nulls(col_name: str, s: pd.Series, meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that null ratio in synthetic data is not wildly different
    from the profile (within a tolerance).
    """
    expected_null_ratio = meta.get("null_ratio", 0.0)
    actual_null_ratio = float(s.isna().mean())

    # Allow some drift: expected * 1.5 plus a small buffer
    allowed_max = min(1.0, expected_null_ratio * 1.5 + 0.05)

    success = actual_null_ratio <= allowed_max

    return {
        "expectation_type": "null_ratio_similar",
        "column": col_name,
        "success": success,
        "expected_null_ratio": expected_null_ratio,
        "actual_null_ratio": actual_null_ratio,
        "allowed_max_null_ratio": allowed_max,
    }


def _validate_column_in_set(col_name: str, s: pd.Series, meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    For low-cardinality columns, check that most values are from the
    reference value set observed in Prod.
    """
    allowed_values = meta.get("distinct_values_sample") or []
    if not allowed_values:
        return {
            "expectation_type": "in_set_skipped",
            "column": col_name,
            "success": True,
            "reason": "No allowed_values in profile",
        }

    non_null = s.dropna()
    if len(non_null) == 0:
        # No data to check, treat as neutral success
        return {
            "expectation_type": "in_set_neutral",
            "column": col_name,
            "success": True,
            "reason": "All values are null; skipping in-set check",
        }

    in_allowed = non_null.isin(allowed_values)
    ratio_in_allowed = float(in_allowed.mean())
    success = ratio_in_allowed >= 0.95

    return {
        "expectation_type": "values_in_set",
        "column": col_name,
        "success": success,
        "allowed_values_sample": allowed_values[:10],
        "ratio_in_allowed": ratio_in_allowed,
        "threshold": 0.95,
    }


def _validate_column_range(col_name: str, s: pd.Series, meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    For numeric columns, check that most values fall within the
    approximate outlier bounds learned from Prod.
    """
    bounds = meta.get("outlier_bounds")
    if not bounds:
        return {
            "expectation_type": "range_skipped",
            "column": col_name,
            "success": True,
            "reason": "No numeric bounds in profile",
        }

    non_null = s.dropna()
    if len(non_null) == 0:
        return {
            "expectation_type": "range_neutral",
            "column": col_name,
            "success": True,
            "reason": "All values are null; skipping range check",
        }

    lower = bounds["lower"]
    upper = bounds["upper"]
    between = (non_null >= lower) & (non_null <= upper)
    ratio_in_range = float(between.mean())

    # Require 98% of values within range, similar to GE "mostly=0.98"
    success = ratio_in_range >= 0.98

    return {
        "expectation_type": "values_in_range",
        "column": col_name,
        "success": success,
        "lower_bound": lower,
        "upper_bound": upper,
        "ratio_in_range": ratio_in_range,
        "threshold": 0.98,
    }


def validate_df(table: str, df: pd.DataFrame, profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    Lightweight data quality validation that mimics some Great Expectations behavior,
    but uses only pandas and the profile (no GE dependency).

    Returns:
        {
          "success": bool,
          "statistics": {...},
          "details": [ ... per-check dicts ... ]
        }
    """
    results: List[Dict[str, Any]] = []

    for col_name, meta in profile["columns"].items():
        if col_name not in df.columns:
            # Model might miss columns; treat as a failed check so you can see it
            results.append(
                {
                    "expectation_type": "column_present",
                    "column": col_name,
                    "success": False,
                    "reason": "Column missing in synthetic dataframe",
                }
            )
            continue

        s = df[col_name]

        # 1) Null ratio similarity
        results.append(_validate_column_nulls(col_name, s, meta))

        # 2) In-set check for low-cardinality columns
        if meta.get("distinct_count", 0) <= 50:
            results.append(_validate_column_in_set(col_name, s, meta))

        # 3) Numeric range check if bounds available
        if "outlier_bounds" in meta:
            # Safely attempt numeric conversion
            try:
                s_numeric = pd.to_numeric(s, errors="coerce")
                results.append(_validate_column_range(col_name, s_numeric, meta))
            except Exception as e:
                results.append(
                    {
                        "expectation_type": "range_error",
                        "column": col_name,
                        "success": False,
                        "error": str(e),
                    }
                )

    # Aggregate statistics
    total = len(results)
    successful = sum(1 for r in results if r.get("success", False))
    unsuccessful = total - successful
    success = (unsuccessful == 0)

    stats = {
        "evaluated_expectations": total,
        "successful_expectations": successful,
        "unsuccessful_expectations": unsuccessful,
        "success_percent": (successful / total * 100.0) if total > 0 else None,
    }

    return {
        "success": success,
        "statistics": stats,
        "details": results,
    }
