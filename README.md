# Indice Bleu

Context-aware, explainable football player evaluation.

Indice Bleu scores players 0–100 against **role peers**, from documented,
reproducible metrics. Every score shows its sample size, reliability, data
coverage and methodology version. Features the data cannot support (off-ball
movement, underutilisation) are shown as gaps, never simulated.

**Status:** Phase 1 (data foundation) + scoring methodology v0.2, tested on
StatsBomb Open Data (four 2015/16 leagues, UEFA Euro 2024), plus a first
league-season comparison of Barcola, Olise and Cherki. There is no web UI
yet, deliberately. The project uses free data only.

## First comparison: 2024/25 league season
Against 276 wingers and attacking midfielders in the top five leagues:

| | Score | Attacking | Creativity | Progression | Defending | Team-adjusted |
|---|---|---|---|---|---|---|
| Olise | 91 | 91 | 97 | 91 | 76 | 72 |
| Barcola | 81 | 99 | 80 | 72 | 62 | 62 |
| Cherki | 80 | 75 | 99 | 84 | 36 | 74 |

The plain score puts Olise first. Once the dominance of PSG and Bayern is
removed, Olise and Cherki are level and Barcola is third.
The score describes how players contribute; plain xG + xA still predicts
results at least as well.
[How to read this](docs/methodology.md#league-season-comparison-202425).

## Quick start

```bash
pip install -e .[dev]
python -m pytest                        # offline unit tests
indice-bleu coverage Barcola Olise Cherki
indice-bleu build 55 282                # download + compute Euro 2024
indice-bleu profile 55 282 "Lamine Yamal"
indice-bleu evaluate 55 282 --role W
indice-bleu compare Barcola Olise Cherki # full 2024/25 league season
indice-bleu compare Barcola Olise Cherki --methodology v0.3   # experimental, learned weights
```

Raw downloads go to `data/raw/` (with `provenance.jsonl`). Derived outputs
go to `data/derived/<competition>_<season>/`, with a `manifest.json` pinning
input hashes, the git SHA and the methodology fingerprint. `data/` is
git-ignored. Set `INDICE_BLEU_DATA` to relocate both.

## Documentation
* [Product plan](docs/product-plan.md): vision, architecture, roadmap, case studies
* [Data sources](docs/data-sources.md): licensing, coverage and limits
* [Methodology](docs/methodology.md): definitions, scoring and evaluation results

## Data attribution
Analyses built on StatsBomb Open Data: data provided by **StatsBomb (Hudl)**.
Use is subject to their terms at https://github.com/statsbomb/open-data.
League-season totals: FBref / Opta through a community copy, for private
analysis only. Positions: transfermarkt-datasets (CC0).
