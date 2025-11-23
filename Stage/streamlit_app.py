import streamlit as st
import pandas as pd

from db_utils import PROD_DB_PATH, get_tables
from stage_pipeline import run_pipeline_for_table

st.set_page_config(page_title="ProdAware Data Generator", layout="wide")

st.title("ProdAware Data Generator")

with st.sidebar:
    st.header("Configuration")
    prod_tables = get_tables(PROD_DB_PATH)
    table_name = st.selectbox("Choose Prod table", prod_tables)
    n_rows = st.number_input("Number of synthetic rows", min_value=1, max_value=10000, value=1000)
    load_to_stage = st.checkbox("Load into Stage (append)", value=False)

st.subheader("Prompt for synthetic data")
default_prompt = (
    "Generate realistic, prod-like rows including a small percentage of bad records "
    "and outliers similar to existing data. Respect foreign key relationships."
)
user_prompt = st.text_area(
    "Describe the scenario / requirements:",
    value=default_prompt,
    height=160,
)

if st.button("Generate synthetic data"):
    with st.spinner("Generating synthetic data via Groq and validating with Great Expectations..."):
        result = run_pipeline_for_table(
            table=table_name,
            n_rows=int(n_rows),
            user_prompt=user_prompt,
            dry_run=not load_to_stage,
        )

    df: pd.DataFrame = result["df"]
    validation = result["validation"]

    st.success("Generation completed.")
    st.write("### Synthetic data sample")
    st.dataframe(df.head(50))

    st.write("### Validation summary (Great Expectations)")
    st.json(validation)

    if load_to_stage:
        if validation["success"]:
            st.success(f"✅ Data loaded into Stage table `{table_name}`.")
        else:
            st.warning(
                "Data was loaded into Stage (because the checkbox was enabled), "
                "but validation did not fully pass. Review expectations and failed checks."
            )
    else:
        st.info(
            "Dry run only — data has NOT been written to Stage. "
            "Enable 'Load into Stage (append)' to write synthetic data."
        )
