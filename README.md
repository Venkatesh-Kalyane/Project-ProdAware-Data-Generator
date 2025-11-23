# 🧪 ProdAware Data Generator
### _Production-Aware Synthetic Data Generation Using GenAI, SQLite, and Streamlit_

ProdAware Data Generator is a dynamic synthetic data generation framework powered by GenAI. It automatically profiles production databases, discovers schema structure, column statistics, FK relationships, and generates realistic synthetic data— including valid records, invalid records, and outliers.

This enables safe and accurate testing in non-production environments (Stage / QA / Dev) without exposing real sensitive data.

---

## 🚀 Features

| Capability | Description |
|-----------|-------------|
| **Schema-driven synthetic generation** | Reads Prod table schema, distinct values, FK relationships & statistical distributions |
| **Outlier & bad record creation** | Mimics real-world dirty production behavior |
| **Foreign-key aware generation** | Maintains referential links between tables (order → customer → store) |
| **Validation engine** | Lightweight quality checks inspired by Great Expectations |
| **Automatic Stage DB load** | Creates Stage tables if missing, otherwise appends |
| **Interactive UI** | Streamlit application for prompt-driven generation |
| **Dynamic & scalable** | Works with wide tables (700+ columns) |

---

## 📂 Folder Structure

```plaintext
ProdAware Data Generator/
│
├── Prod/
│   └── prod_db_init.py                  # Creates prod.db with sample seeded tables
│
├── Stage/
│   ├── db_utils.py                      # Database utilities for Prod + Stage DB
│   ├── profiling.py                     # Build schema & statistical profile from Prod data
│   ├── ge_utils.py                      # Lightweight validation implementation
│   ├── stage_pipeline.py                # LLM pipeline + validation + Stage load
│   ├── stage_db_init.py                 # (Optional) create Stage tables from Prod schema
│   └── streamlit_app.py                 # Streamlit UI
│
├── .env                                 # GROQ_API_KEY
├── requirements.txt                     # Python dependencies
│
└── Sample_Output/
    ├── Customer_table.png
    ├── Order_table.png
    ├── Store_table.png
    └── Validation_using_GE.png

⚙️ Setup & How to Run
1. Install dependencies
pip install -r requirements.txt

2. Configure environment

Create a .env file in the project root:

GROQ_API_KEY=your_groq_api_key_here

3. Seed Production DB
cd Prod
python prod_db_init.py

4. (Optional) Initialize Stage tables
cd ../Stage
python stage_db_init.py

5. Launch Streamlit UI
streamlit run streamlit_app.py


Open in browser at http://localhost:8501.