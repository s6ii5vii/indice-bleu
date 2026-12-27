# Indice Bleu

Context-aware, explainable football player evaluation.

Indice Bleu scores players 0–100 against **role peers**, from documented,
reproducible metrics. Every score shows its sample size, reliability, data
coverage and methodology version. Features the data cannot support (off-ball
movement, underutilisation) are shown as gaps, never simulated.

**Status:** Phase 1 (data foundation) + first scoring methodology (v0.1),
validated end to end on StatsBomb Open Data (UEFA Euro 2024). There is no
web UI yet, deliberately.

## Key finding so far
Free open data contains **~194 minutes of Barcola (none for PSG), 0 of
Olise and ~108 of Cherki**. The three case studies need licensed
league-season data. See [docs/data-sources.md](docs/data-sources.md).

## Quick start

```bash
pip install -e .[dev]
python -m pytest                        # offline unit tests
indice-bleu coverage Barcola Olise Cherki
indice-bleu build 55 282                # download + compute Euro 2024
indice-bleu profile 55 282 "Lamine Yamal"
indice-bleu evaluate 55 282 --role W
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
