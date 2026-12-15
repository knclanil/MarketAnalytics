# MarketAnalytics — Fiscal year release deployment

## 1. Prepare and merge

Use the existing `knclanil/MarketAnalytics` repository, not a new repository. Extract the release ZIP outside your working checkout. From an up-to-date, clean checkout of `main`, create a backup tag and a release branch:

```bash
git switch main
git pull --ff-only
git tag backup-before-fy-20261215
git switch -c release/fiscal-year
```

Copy the **contents** of the extracted `MarketAnalytics-main/` directory into the checkout, including `.github/` and `.streamlit/`. Do not nest the directory, delete unrelated files, overwrite local credentials, or copy caches. Review `git status` and `git diff` carefully: the package also includes the preceding NSE recovery changes. Reconcile any newer upstream edits before committing. Stage only reviewed files, commit, push the release branch, and open a pull request into `main`.

## 2. Test before merging

From the repository root, using Python 3.11 or 3.12 in a virtual environment:

```bash
python -m pip install -r frontend/requirements.txt pytest
python -m pytest -q investment_intelligence/test_fiscal_year.py investment_intelligence/test_stage1_coverage.py frontend/test_financial_consumption.py frontend/test_company_financial_history.py
python -m streamlit run frontend/app.py
```

Check the GitHub Actions **CI | Dashboard UI regression** run on the pull request. Do not merge on failures. The targeted fiscal-year tests above are additional checks, not a substitute for CI.

## 3. Deploy the dashboard

Merge the reviewed pull request into `main`. For the existing Streamlit deployment, retain the repository, branch and secrets; the app entry point is `frontend/app.py`. Allow the deployment to rebuild, or reboot the app if it continues serving the old code. For a new deployment, select that entry point and `main`; use the dependencies in `frontend/requirements.txt`.

Keep `DASHBOARD_REPO` (defaults to `knclanil/MarketAnalytics`) and the existing `DASHBOARD_TOKEN` if required for private repository access. Never commit tokens. The dashboard reads published investment data from the `investment-data` branch.

## 4. Publication and optional recovery

The FY display change is computed from existing dates: **no database migration or full financial download is needed**. To regenerate coverage and published research, run GitHub Actions **03 | Investment intelligence and publication** using Run workflow on `main`. This is a real publication job, not a dry run. It updates `investment-data` and may write warehouse data depending on configuration. Preserve existing `INVESTMENT_ENABLE_WRITES` settings; review them before running. Keep existing GCP project, dataset, location, workload identity provider and service account settings (`GCP_PROJECT_ID`, `BIGQUERY_DATASET`, `BIGQUERY_LOCATION`, `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`). Check the run logs and `investment-intelligence-<run_id>` artifact. The scheduled publication runs at 11:43 UTC daily.

Only if financial observations need recovery, run **India | Financial Data Recovery** separately with the verified company ISIN and desired `start_year` (default 2022). Avoid `ALL` for a targeted pilot. It invokes publication after successful recovery. Review the `india-financial-recovery-<run_id>` artifact. This is not required for FY labels.

## 5. Production acceptance checklist

- India annual revenue, income statement, balance sheet and cash flow tables show FY26, FY25, FY24 in descending order where available.
- India Period alignment control can switch back to exact reported dates.
- USA historical and canonical annual comparisons use FY labels.
- Quarterly and other nonannual periods retain actual dates.
- Table exports match the displayed labels; observation exports preserve actual dates.
- Missing values remain missing; ambiguous same-year observations are not silently combined.
- Nestlé India FY23 is not assumed to be a normal annual period; FY24 duration is only known when source dates exist. This release does not recover missing filings or fully implement statutory calendar validation.
- Regenerated coverage reports use period-end year; do not compare directly with older shifted-year reports.
- Global combined history, duration-aware growth and full statutory calendar support remain outside this release.

## 6. Rollback

If the dashboard fails, revert the release merge/commit through a reviewed pull request and redeploy the previous code. Do not reset or force-push `main`. If publication was run, review its changes separately; code rollback does not undo warehouse writes or restore the publication branch. Preserve previous publication commit IDs and database backups before any write-enabled job. No database deletion is part of this deployment.

These instructions were prepared from the packaged source and workflow definitions. Live GitHub, Streamlit and BigQuery deployment has not been executed or verified.
