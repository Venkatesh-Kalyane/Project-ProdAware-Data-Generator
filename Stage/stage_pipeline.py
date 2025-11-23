import os
import json
from typing import Dict, Any, Tuple, List

import pandas as pd
from groq import Groq, GroqError
from dotenv import load_dotenv

from profiling import profile_table
from ge_utils import validate_df
from db_utils import create_table_like_prod, append_df_to_stage

# Load environment variables from .env (at project root)
load_dotenv()

GROQ_MODEL = "openai/gpt-oss-120b"  # change if needed


def _get_groq_client() -> Groq:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Please add it to your environment or .env file.\n"
            "Example .env entry:\n\nGROQ_API_KEY=your_real_api_key_here"
        )
    return Groq(api_key=api_key)


def _build_system_prompt() -> str:
    return (
        "You are a senior data engineer generating synthetic tabular data.\n"
        "You MUST:\n"
        "- Strictly follow the provided table schema and column names.\n"
        "- Respect data types, ranges, distinct values, and foreign key constraints.\n"
        "- Preserve approximate distributions, including a small fraction of bad records and outliers.\n"
        "- Return ONLY valid JSON: an array of objects, one per row.\n"
        "- Do NOT include any comments, explanations, or backticks.\n"
    )


def _summarize_profile(profile: Dict[str, Any]) -> str:
    lines = [
        f"Table: {profile['table']}",
        f"Approx row_count: {profile['row_count']}",
        "Columns (name | dtype | null_ratio | sample/range):",
    ]

    # To avoid token blow-up, limit columns in prompt
    for name, col in list(profile["columns"].items())[:120]:
        line = f"- {name} | {col['dtype']} | null_ratio={col['null_ratio']:.2f}"
        if "stats" in col:
            s = col["stats"]
            line += f" | range≈[{s['min']:.2f}, {s['max']:.2f}]"
        else:
            sample = col.get("distinct_values_sample") or col.get("example_values", [])
            if sample:
                line += " | sample=" + ", ".join(map(str, sample[:5]))
        lines.append(line)

    if len(profile["columns"]) > 120:
        lines.append(f"... {len(profile['columns']) - 120} more columns omitted in summary.")

    if profile["foreign_keys"]:
        lines.append("Foreign keys:")
        for fk in profile["foreign_keys"]:
            lines.append(
                f"- {fk['from']} REFERENCES {fk['table']}({fk['to']})"
            )

    return "\n".join(lines)


def _safe_json_array_loads(text: str) -> List[Dict[str, Any]]:
    """
    Try hard to parse a JSON array from model output.

    Strategy:
    1) Direct json.loads(text)
    2) If that fails, extract substring between first '[' and last ']' and try again.
    3) If that still fails, scan for complete {...} objects by tracking brace depth,
       parse each individually, and return the list of successfully parsed rows.
    """
    text = text.strip()

    # Attempt 1: direct parse
    try:
        data = json.loads(text)
        # If it's a single object, wrap in list
        if isinstance(data, dict):
            return [data]
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass

    # Attempt 2: substring between first '[' and last ']'
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1 and end > start:
        candidate = text[start : end + 1].strip()
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return [data]
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass

    # Attempt 3: scan for complete JSON objects {...} using brace depth
    objs: List[Dict[str, Any]] = []
    depth = 0
    current_start = None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                current_start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and current_start is not None:
                # We have a full { ... } object
                obj_str = text[current_start : i + 1]
                try:
                    obj = json.loads(obj_str)
                    if isinstance(obj, dict):
                        objs.append(obj)
                except json.JSONDecodeError:
                    # skip invalid fragment
                    pass
                current_start = None

    if objs:
        # We managed to parse at least some full objects
        return objs

    # If we get here, nothing worked
    snippet = text[:1000]
    raise RuntimeError(
        "Model did not return valid JSON even after cleanup.\n"
        f"Snippet of raw content:\n{snippet}"
    )


def generate_synthetic_data_for_table(
    table: str,
    n_rows: int,
    user_prompt: str,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    profile = profile_table(table)
    profile_text = _summarize_profile(profile)
    system_prompt = _build_system_prompt()

    user_content = (
        f"{profile_text}\n\n"
        f"Now generate {n_rows} NEW synthetic rows for table '{table}'.\n"
        f"User requirements / scenario: {user_prompt}\n\n"
        "Return ONLY a JSON array of objects, with keys EXACTLY matching the column names."
    )

    client = _get_groq_client()

    try:
        completion = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            temperature=0.2,  # lower temperature to reduce formatting drift
        )
    except GroqError as e:
        raise RuntimeError(f"Error calling Groq API: {e}") from e

    content = completion.choices[0].message.content.strip()

    # Strip ```json fences if the model adds them
    if content.startswith("```"):
        parts = content.split("```")
        if len(parts) >= 2:
            content = parts[1]
        content = content.strip()
        if content.lower().startswith("json"):
            content = content[4:].strip()

    # Parse JSON into DataFrame (robust)
    rows = _safe_json_array_loads(content)
    df = pd.DataFrame(rows)

    return df, profile


def run_pipeline_for_table(
    table: str,
    n_rows: int,
    user_prompt: str,
    dry_run: bool = True,
) -> Dict[str, Any]:
    df, profile = generate_synthetic_data_for_table(table, n_rows, user_prompt)
    validation = validate_df(table, df, profile)

    if not dry_run and validation["success"]:
        create_table_like_prod(table)
        append_df_to_stage(df, table)

    return {
        "df": df,
        "validation": validation,
    }
