# Supply Chain Inventory, Lead-Time & Stockout Workbench

Interactive Streamlit workbench for monitoring stock coverage, supplier lead-time variability, and stockout exposure across SKUs and warehouses.

## Key Capabilities
- **Multi-Source Data Audit:** Validates inputs and flags anomalies, missing values, and out-of-range records before computing metrics.
- **Analytics & Diagnostics:** Evaluates days of cover, demand/lead-time spikes, Z-scores, and supply disruption scenarios.
- **Scenario Stress Testing:** Compares baseline performance against interactive shock/what-if scenarios.
- **Structured Workbench Views:** Organized across **Overview**, **Visual Analytics**, **Tables & Audit**, and **Source Code**.

## Run Locally
1. Install dependencies: `pip install -r requirements.txt`
2. Launch Streamlit app: `streamlit run app.py`
