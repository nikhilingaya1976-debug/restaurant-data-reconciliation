# Restaurant Data Reconciliation & Entity Matching Pipeline

Find delivery payments that differ from POS receipts, down to the order and restaurant. The demo generates 50 single-line orders observed by both systems (100 CSV rows). Both sources use USD and the same order IDs. Adding their totals together would double-count sales.

## Run locally

Use Python 3.11+ from the repository root. These commands use a POSIX shell.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m data.generate_messy_data
python -m src.warehouse
python -m pytest -q -s
```

On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`. The generator overwrites both sample exports. Skip it when using your own files. Each warehouse run rebuilds the local tables and replaces the report and review CSV. Generated files are ignored by Git.

## Architecture

1. **Export** — `data/generate_messy_data.py` writes `data/pos_exports.csv` and `data/delivery_app_exports.csv`. Both require the ordered header `order_id,day,restaurant,address,item,total`, ISO dates and nonnegative dollar amounts with at most two decimal places. Missing IDs, invalid dates or amounts, malformed rows and duplicate IDs within a source fail the run.
2. **Validate** — `src/schemas.py` defines strict Pydantic payment and sale models. `src/cleaner.py` preserves payments in integer cents before classifying items as Entree, Side, Beverage, Dessert or Fee. Aliases and RapidFuzz resolve menu variations. Item scores below 85 go to review.
3. **Resolve** — `src/entity_matcher.py` normalizes punctuation, case and abbreviations. It requires an exact normalized address in the venue directory and accepts name scores of at least 85. Scores from 70 to below 85 receive an advisory review. All unresolved rows stay in `low_confidence_pile.csv` with original fields and scores. Update the directory, menu and aliases before using a different restaurant group.
4. **Reconcile** — `src/warehouse.py` loads all validated payments and high-confidence sales into `restaurant.duckdb`. `src/pipeline.sql` joins orders across sources, retaining missing counterparts. Only pairs agreeing on day, venue and item contribute to gaps. Weekly source totals include pending orders. Weeks start Monday and use the POS day when available.
5. **Investigate** — Open `weekly_report.md` for exceptions. For example, ORD-1003 shows $8.50 at POS and $7.25 on delivery. Check the $1.25 difference against discounts and settlement records before treating it as lost revenue. Correct unresolved inputs and rerun the warehouse.

## Optional Gemini review

With no `GEMINI_API_KEY`, a local token-overlap rule suggests possible matches. Setting the environment variable sends the two restaurant names for borderline cases to Gemini 2.5 Flash. Network failures and unusable answers fall back to the mock. Neither reviewer can promote a low-confidence row. Tests disable live calls.

## Sample output

The eight hand-labelled venue cases include four known matches and four expected rejections. Accuracy counts correct decisions, precision measures correct accepted matches, and recall measures known matches recovered. This small regression set does not estimate production performance.

```text
Venue accuracy=100.0% precision=100.0% recall=100.0%
```

### Executive summary

For the week of 2026-03-02, POS recorded $465.91 and delivery recorded $462.41. Across 46 matched orders, delivery fell short by $4.00 and exceeded POS by $0.50 on other orders. 4 orders need review before settlement.
