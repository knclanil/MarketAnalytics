# XBRL reporting-period repair

Source audit: 46 FourD contexts in the bundled XML archive have a start date different from the same-context DateOfStartOfReportingPeriod, with matching end dates. TCS fixture 23829d8d... has OneD and FourD both starting 2023-01-01 in XML contexts, but FourD explicitly declares 2022-04-01. Expenses are 381680000000 quarterly and 1439920000000 annual. Do not infer from context names.

The recovery extractor uses unique same-context reporting dates when end dates agree; ambiguous declarations are excluded. Raw context start and effective start are preserved. Taxonomy-verified repaired facts suppress matching legacy extraction at read time, without deleting warehouse evidence. Nine-month facts are retained in scoped history. Unmapped qualified tags are counted in recovery diagnostics. No new taxonomy aliases are assumed. Existing revision verification gate remains unchanged; automated exchange revision verification is outstanding.

Annual replay fixture regression: 541 to 773 candidate records (232 additional), not a count of unique recovered revenue observations. Existing 12 other-bank-balance checks remain. Fixed-grid coverage summary now separates expanded scope. Cache replays bundled XML and newly cached downloads; older live filings absent from cache may still require retrieval. Existing URL skip logic remains for those filings. Cache retention is subject to GitHub limits.

## Deploy
1. Back up main and retain previous publication artifacts. Extract release and merge into a release branch, preserving .github and existing configuration/secrets. Review diff, run tests and merge.
2. In GitHub Actions run India | Financial Data Recovery, initially with ALL and start_year 2022. Existing credentials and dataset remain unchanged. The workflow runs tests, restores cache, replays fixtures and publishes evidence; publication follows automatically.
3. Download recovery and investment intelligence artifacts. Inspect corrected_context_period, ambiguous_reporting_dates, unmapped_tag diagnostics, coverage-after-fixed.json and coverage-summary.json. Compare india-nse-conflicts.csv with run 49592350835. Verify TCS annual and quarterly expenses separately, then INFY/HCLTECH/NESTLEIND revenue and FY labels. Check warehouse integrity before accepting release.
4. No schema migration or full reload required. Roll back by reverting the code commit and regenerating publication; appended evidence remains, so rollback is not a warehouse restoration. Do not delete evidence without a separately reviewed migration.

## Limits
No live BigQuery or exchange access was used. The 7,757 production conflicts have not been reconciled. Not all within-filing conflicts are date errors. Dimensional facts remain excluded from canonical totals; complete company calendars, rounding resolution, taxonomy mapping expansion and verified filing revision automation remain outstanding. This is a targeted repair, not full acceptance of XBRL-01 through XBRL-06.
