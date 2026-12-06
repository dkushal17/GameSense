# `cricinsights-ml` (A1 Deterministic Historical Feature Tables)

This package builds deterministic, pre-cutoff historical cricket feature tables for **A1 — Retrospective Tactical Decision Explainer** on the GameSense prototype track (see [ADR 0013](../docs/adr/0013-retrospective-decision-explainer-features.md)).

> [!IMPORTANT]
> Per `rules.md` §2 rule 1 and ADR 0011/0013, `ml/` contains **deterministic feature table extraction only** — no trained predictive ML models live here during MVP.

## What Is Generated

From Cricsheet IPL JSON matches strictly before `cutoff_date` (`2026-05-31`, excluding target match `1535465`):

1. **Batter vs Bowler matchups** (`batter_vs_bowler`)
2. **Batter vs Bowling Type** (`pace` / `spin` / `unknown`)
3. **Shot effectiveness by direction** (`unavailable_dimensions.shot_effectiveness_by_direction`, explicitly `available: false`, `sample_size: 0`)
4. **Batter scoring patterns** (overall and `powerplay` / `middle` / `death`, with dot-ball, strike-rotation, and boundary percentages)
5. **Bowler effectiveness by match phase** (`overall`, `powerplay`, `middle`, `death`)
6. **Delivery line and length effectiveness** (`unavailable_dimensions.delivery_line_length_effectiveness`, explicitly `available: false`, `sample_size: 0`)
7. **Historical venue performance** (`Narendra Modi Stadium, Ahmedabad` / `Sardar Patel Stadium, Motera, Ahmedabad`)
8. **Dot-ball & boundary percentages** plus `sample_size`, `sample_unit`, `meets_min_sample` (`>= 30`), and `data_source` on every metric block.

## CLI Usage

```powershell
# Generate feature tables for IPL 2026 Final (1535465) strictly before 2026-05-31
$env:PYTHONPATH = "ml/src"
.\backend\.venv\Scripts\python.exe -m cricinsights_ml `
  --zip-url https://cricsheet.org/downloads/ipl_json.zip `
  --match-id 1535465 `
  --cutoff-date 2026-05-31 `
  --output ml/data/features_1535465.json
```
