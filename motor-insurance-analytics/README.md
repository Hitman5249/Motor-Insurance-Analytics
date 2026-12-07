# Motor Insurance Pricing with Hadoop and Spark

| Path | Purpose |
|---|---|
| `notebooks/Motor_Insurance_Analytics.ipynb` | Full pipeline (Steps 0–10). In Colab: Runtime → Run all. Prints the dashboard link at the end. |
| `dashboard/app.py` | Streamlit dashboard; reads only `dashboard/data/` (no Spark needed). |
| `dashboard/data/` | Results exported by the notebook. |
| `docs/reference_run.html` | A complete executed run, for reference. |

Run the dashboard locally: `cd dashboard && pip install -r requirements.txt && streamlit run app.py`

Data: Mendeley Data sw4jmdb2sm (Spanish motor portfolio 2022–2024); Eurostat HICP prc_hicp_aind (CP0723, Spain).
