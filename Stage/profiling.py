from typing import Dict, Any
import numpy as np
import pandas as pd

from db_utils import PROD_DB_PATH, get_table_schema, get_foreign_keys, read_table_as_df


def profile_table(table: str, sample_rows: int = 1000) -> Dict[str, Any]:
    df = read_table_as_df(PROD_DB_PATH, table, limit=sample_rows)
    schema = get_table_schema(PROD_DB_PATH, table)
    fks = get_foreign_keys(PROD_DB_PATH, table)

    col_profiles: Dict[str, Any] = {}
    for col in df.columns:
        s = df[col]
        non_null = s.dropna()
        prof: Dict[str, Any] = {}
        prof["dtype"] = str(s.dtype)
        prof["null_ratio"] = float(s.isna().mean())
        distinct = non_null.unique()
        prof["distinct_count"] = int(len(distinct))

        if len(distinct) <= 50:
            prof["distinct_values_sample"] = [str(v) for v in distinct[:50]]
        else:
            prof["distinct_values_sample"] = [str(v) for v in distinct[:10]]

        if np.issubdtype(s.dtype, np.number):
            desc = non_null.describe(percentiles=[0.01, 0.05, 0.95, 0.99])
            prof["stats"] = {
                "min": float(desc["min"]),
                "max": float(desc["max"]),
                "mean": float(desc["mean"]),
                "p01": float(desc["1%"]),
                "p05": float(desc["5%"]),
                "p95": float(desc["95%"]),
                "p99": float(desc["99%"]),
            }
            q1, q3 = np.percentile(non_null, [25, 75])
            iqr = q3 - q1
            prof["outlier_bounds"] = {
                "lower": float(q1 - 1.5 * iqr),
                "upper": float(q3 + 1.5 * iqr),
            }
        else:
            prof["example_values"] = [str(v) for v in non_null.head(5)]

        col_profiles[col] = prof

    return {
        "table": table,
        "row_count": int(len(df)),
        "schema": schema,
        "foreign_keys": fks,
        "columns": col_profiles,
    }
