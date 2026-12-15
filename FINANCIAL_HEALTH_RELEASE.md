# Financial health candidate
Merge the repository contents into main and deploy the existing Streamlit app. Existing investment-data history parquet and identity CSV are consumed directly; no schema changes or new workflow required. Select Investment Intelligence > Financial health.

Implemented: annual financial trends, consistent INR crore / USD million, multi-company comparison, industry and factor filters, Piotroski signal diagnostics, gross profitability, cash-flow accrual ratio and four custom percentile scores plus composite. Custom components are equal weighted within each dimension; composite weights 30/30/20/20. Minimum five peers; all components required. No verified equity issuance in existing history, so full F-score is unavailable. Annual end-date spacing is checked but duration is not certified. Uses legacy history, not canonical India evidence. No live dashboard or warehouse test.

Not implemented: remaining academic models (Mohanram, original QMJ, Altman, Beneish, Ohlson, Greenblatt, Fama-French), Sankey/waterfall, complete statement mapping, quarterly scoring, specialized industries, new publication tables, backtesting, outstanding XBRL/publication fixes. This is a partial candidate, not the requested complete release. Roll back by reverting the added modules and frontend/investment.py changes.

### Grouped bar comparison update
Financial Health historical metric and score charts now use Plotly grouped bars, with fiscal years ascending, stable company colors within a selection, explicit units, missing observations omitted and negative values retained. Ratio scores display as percentages; bounded scores use their native ranges. Other dashboard pages are unchanged. Two chart unit tests passed locally; live Streamlit and production data were not tested. This remains a candidate, not the complete release.

### Company-first grouped bars
Historical charts now group by company, with chronological financial-year bars within each company and a year-based color legend. Missing values remain blank. Applies to Financial Health only.
