# Indice Bleu

Context-aware, explainable football player evaluation.

Indice Bleu scores players 0–100 against **role peers**, from documented,
reproducible metrics. Every score shows its sample size, reliability, data
coverage and methodology version. Features the data cannot support (off-ball
movement, underutilisation) are shown as gaps, never simulated.

**Status:** Phase 1 (data foundation) + scoring methodology v0.4, built on
four 2015/16 leagues and tested on five unseen 2017/18 leagues, plus a first
league-season comparison of Barcola, Olise and Cherki, player pages in the
browser and case studies of [Barcola](docs/barcola.md),
[Olise](docs/olise.md) and [Cherki](docs/cherki.md). The project uses free data only.

## Player pages
`indice-bleu pages --open` writes one HTML file and opens it: rankings that
start with the French players, a profile for everyone with 900+ minutes, a
comparison of any two players, and how the score works. No server, no
internet needed once it is written.

The 2024/25 page is **for your own use only**: that data may not be
republished. A page you want to share must come from the open data, for example
`indice-bleu pages wyscout France` (Ligue 1 2017/18), with its source credit.

## First comparison: 2024/25 league season
Against 276 wingers and attacking midfielders in the top five leagues:

| | Value | Score | Attacking | Creativity | Progression | Defending | Team-adjusted rank |
|---|---|---|---|---|---|---|---|
| Barcola | +0.24 | 100 | 99 | 95 | 96 | 84 | 6 |
| Olise | +0.22 | 99 | 93 | 99 | 95 | 93 | 15 |
| Cherki | +0.16 | 98 | 80 | 100 | 91 | 31 | 1 |

Barcola and Olise are level at the top, Cherki just behind. Once the dominance
of PSG and Bayern is removed, Cherki comes first. Value is the xG difference per
90 minutes that comes with the player instead of an average one in his role.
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
indice-bleu build wyscout France         # Ligue 1 2017/18: Mbappé, Neymar, Thauvin
indice-bleu pages --open                 # the 2024/25 season in the browser
indice-bleu pages wyscout France --open  # the Ligue 1 season built above
```

Raw downloads go to `data/raw/` (with `provenance.jsonl`). Derived outputs
go to `data/derived/<competition>_<season>/`, with a `manifest.json` pinning
input hashes, the git SHA and the methodology fingerprint. Pages go to
`data/pages/`. `data/` is git-ignored. Set `INDICE_BLEU_DATA` to relocate it.

## Documentation
* [Product plan](docs/product-plan.md): vision, architecture, roadmap, case studies
* [Data sources](docs/data-sources.md): licensing, coverage and limits
* [Case study: Barcola](docs/barcola.md): is he one of the most valuable left wingers to his team?
* [Case study: Olise](docs/olise.md): is he one of the best wingers in the top five leagues?
* [Case study: Cherki](docs/cherki.md): does his level hold when the role, the opponents and the club change?
* [Methodology](docs/methodology.md): definitions, scoring and evaluation results

## Data attribution
Analyses built on StatsBomb Open Data: data provided by **StatsBomb (Hudl)**.
Use is subject to their terms at https://github.com/statsbomb/open-data.
2017/18 events: Wyscout, published by
[Pappalardo et al. (2019)](https://doi.org/10.1038/s41597-019-0247-7).
League-season totals: FBref / Opta through a community copy, for private
analysis only. Positions: transfermarkt-datasets (CC0).
