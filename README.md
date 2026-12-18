# Movie posters, opening-weekend revenue and IMDb votes

We measured four features of 1,523 movie posters from 2012 to 2023. We then compared 1,037 films with complete data to see how poster design relates to opening-weekend revenue and IMDb vote counts.

## Key findings

For films with similar release characteristics, a one-standard-deviation increase in each feature was associated with the following change.

| Poster feature | Estimated change | 95% confidence interval |
|---|---:|---:|
| More tightly clustered visual detail | −8.6% in opening-weekend revenue | −14.2% to −2.6% |
| Larger area gap between the two biggest faces | +8.4% in IMDb vote count plus one | +2.0% to +15.2% |

The [models](Data/results/main_models.csv) account for theater count, budget, genre, release year, runtime, lead actor experience and other poster features. These associations do not establish causation. IMDb votes measure participation, regardless of the rating.

## Project structure

```text
.
├── *.ipynb          Three notebooks to run in the order below
├── Data/
│   ├── sources/     Original tables, source manifest and exclusions
│   ├── prepared/    Linked film records and poster sample
│   ├── posters/     Local poster images
│   ├── models/      YuNet face detector
│   ├── processed/   Cleaned film data and poster features
│   ├── results/     Regression estimates, comparisons and checks
│   └── audits/      Title matching and poster download logs
├── scripts/         Tools to rebuild the film and poster sample
└── other files/
    ├── documents/   Proposal and team work plan
    ├── validation/  Rating sheets and validation scripts
    └── archive/pilot/  Historical files and pilot estimates
```

See the [proposal](other%20files/documents/proposal.pdf) and [work plan](other%20files/documents/project_work_plan.jpg). Use [Data/results/](Data/results/) for current estimates.

## Run the analysis

Use the UDA environment or install the dependencies with `python -m pip install -r requirements.txt`. From the project root, open JupyterLab and run all cells in each notebook in order.

1. [Check data quality](01_data_quality_check.ipynb) checks film IDs, missing values and poster coverage.
2. [Measure poster features](02_features_creation.ipynb) measures how much detail falls in the busiest areas, how tightly it clusters, the size gap between faces and the contrast in detail between the largest face and its surroundings.
3. [Analyze the results](03_statistical_analysis.ipynb) fits the models, compares both outcomes and saves the [results](Data/results/).

To inspect the 1,037 films used in both models, filter the [analysis dataset](Data/processed/film_sample_features.csv) to rows where `in_common_models` is `True`.

## Optional rebuild

The notebooks use the supplied data. **Work in a separate copy if you rebuild the sample**, as the scripts overwrite prepared tables and audit logs.

To rebuild from the linked films and local posters, run `python scripts/download_posters.py --local-only`.

To repeat title matching as well, download the three missing files listed in the [source manifest](Data/sources/source_manifest.csv) into `Data/sources/` and verify their hashes. You need `tmdb_cast.zip`, `title.basics.tsv.gz` and `ratings_expanded.tsv.gz`.

```sh
python scripts/link_films.py Data/sources --ratings Data/sources/ratings_expanded.tsv.gz
python scripts/download_posters.py --local-only
```

After either rebuild, rerun the three notebooks in order.

## CSV file guide

### `Data/sources/` — Original data and references

- [HollywoodMovies2018.csv](Data/sources/HollywoodMovies2018.csv) covers films released from 2012 to 2018, including box-office revenue, theater counts and budgets.
- [HollywoodMovies2019_2023.csv](Data/sources/HollywoodMovies2019_2023.csv) covers 2019 to 2023 and includes runtime and distributor details.
- [source_manifest.csv](Data/sources/source_manifest.csv) lists each source file, its origin, version, URL and SHA-256 hash.
- [window_exclusions.csv](Data/sources/window_exclusions.csv) explains why the reported opening for *Tenet* is difficult to compare with a standard opening weekend.

### `Data/prepared/` — Film and poster samples

- [linked_films.csv](Data/prepared/linked_films.csv) combines box-office records with TMDB and IMDb data for 1,597 eligible films.
- [film_sample.csv](Data/prepared/film_sample.csv) keeps the 1,523 films with usable posters and adds image dimensions and file hashes.

### `Data/audits/` — Selection logs

- [title_match_audit.csv](Data/audits/title_match_audit.csv) records which of the 2,139 original entries `link_films.py` kept and why it excluded the others.
- [poster_retrieval.csv](Data/audits/poster_retrieval.csv) records the poster URL and retrieval status for each film checked by `download_posters.py`, plus dimensions and hashes when available.

### `Data/processed/` — Analysis datasets

- [film_sample_final.csv](Data/processed/film_sample_final.csv) contains the cleaned film records after quality checks and a budget correction.
- [film_sample_features.csv](Data/processed/film_sample_features.csv) adds poster measurements and flags the 1,037 films used in both main models.

### `Data/results/` — Statistical outputs

- [main_models.csv](Data/results/main_models.csv) reports regression estimates, confidence intervals and p-values for opening-weekend revenue and IMDb votes.
- [paired_comparison.csv](Data/results/paired_comparison.csv) tests whether each poster feature has a stronger association with one outcome than the other.
- [robustness_checks.csv](Data/results/robustness_checks.csv) shows how estimates change when restricting the sample to openings in at least 600 theaters, excluding 2020–2021 or including films with missing budgets.
- [spearman_correlations.csv](Data/results/spearman_correlations.csv) shows rank correlations among the four poster features, opening-weekend revenue, IMDb votes and theater count.
