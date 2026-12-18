> Archived pilot. Use the [current project README](../../../../README.md) for the active workflow. Rating sheets and scripts moved to [validation](../../../validation/).

# Team 6 Movie Posters and Opening-Weekend Box Office

## Sample and Results

| Stage | Films |
| --- | ---: |
| Original opening-weekend records from two Lock5Data tables | 2,139 |
| Records that passed the film identity and eligibility checks and could be linked to IMDb vote counts and TMDB poster paths | 1,597 |
| Posters downloaded and verified as usable | 1,523 |
| Films with a comparable opening window, both outcomes, and all four features | 1,233 |
| Films with all four features, both outcomes, and a production budget, included in both main regressions | **1,037** |

The main sample covers English-language, non-animated feature films released from 2012 to 2023. The primary outcome is the log of box office gross for the first theatrical weekend in the United States and Canada. The secondary outcome is log(1 + cumulative IMDb vote count). Both models use the same 1,037 films and control for the log of the number of theaters on the opening weekend.

| Poster feature, per one standard deviation increase | Estimated difference in opening-weekend gross | 95% confidence interval | Holm-adjusted p value |
| --- | ---: | ---: | ---: |
| Detail hotspot share | +9.1% | [1.8%, 16.9%] | .042 |
| Detail spatial compactness | −9.3% | [−15.1%, −3.1%] | .016 |
| Dominant-face area gap | −0.3% | [−6.8%, 6.6%] | .925 |
| Face-to-surround detail contrast | +6.3% | [0.9%, 12.0%] | .044 |

The main regressions also control for release year, genre, production budget, runtime, and the number of films in which the lead actor was billed first in the previous five years. This last measure uses the first-listed cast member's name and release years in TMDB as a proxy for acting experience. Production budgets come from TMDB where available, with positive Lock5Data budgets as the fallback. The dataset records the source of each budget. Within the main sample, 1,011 budgets come from TMDB and 26 from Lock5Data. A sensitivity check includes 196 additional films with missing budgets, filling in each missing log budget with the median log budget for that release year and including a missing-budget indicator. The four features are standardized using the main sample of 1,037 films.

All four Holm-adjusted p values exceed .05 in both the IMDb vote model and the model directly comparing the standardized outcomes. Interpret the estimates alongside their confidence intervals and sensitivity results. The linked records include 74 films with poster paths for which this download produced no usable image. The study uses the default posters in the TMDB snapshot, which may differ from the versions used at the theatrical release.

## Files

| Path | Contents |
| --- | --- |
| `results/analysis_dataset.csv` | 1,523 rows with usable posters, including IMDb and TMDB IDs, box office gross, theater count, vote count, budget, four features, and sample indicators. Use `in_common_models` to identify the 1,037 films in the main sample. |
| `results/coverage_by_year.csv` | Counts for each screening and matching stage by release year. |
| `results/regression_results.csv` | Sequential regressions for both outcomes, confidence intervals, Holm-adjusted p values, paired comparisons, and sensitivity results. |
| `results/box_office_spot_checks.csv` | 29 independent Box Office Mojo checks covering all 12 years. The sample includes one wide and one limited release per year, plus five films with high per-theater grosses. Theater counts match in all 29 cases, and all 29 gross differences fall within the $5,000 rounding tolerance. |
| `results/poster_visual_spot_checks.csv` | The posters for 23 of the 24 yearly box office spot checks were available and visually checked against the displayed film title. |
| `results/title_match_audit.csv` | Match outcomes, exclusions, and reasons for missing data for all 2,139 original box office records. |
| `results/poster_retrieval.csv`, `results/window_exclusions.csv` | Poster download status, image dimensions, hashes, and exceptions to the comparable opening-weekend window. |
| `posters/` | 1,523 original poster image files named by IMDb ID. Their relative paths match those in the tables. |
| `sources/` | The two original Lock5Data tables, source URLs, and snapshot hashes. |
| `annotation_coder_1.csv` through `annotation_coder_3.csv` | Blank scoring sheets for all three raters, each containing 20 calibration posters and the same 160 posters for independent scoring. |

## Reproducing the Analysis

Extract the archive, open the extracted directory, and install the dependencies in a Python 3.12 environment. The package includes the poster files and analysis tables needed to reproduce the results offline after setup.

```bash
python -m pip install -r requirements.txt
python extract_features.py
python analyze_outcomes.py
python verify_analysis.py
```

`verify_analysis.py` checks image hashes, film IDs, both opening-weekend fields, sample indicators, and the external spot-check records. It independently recomputes the main regressions and the standardized outcome comparison using matrix least squares and HC3 standard errors.

To rebuild the links from the original sources, use `sources/source_manifest.csv` to obtain the original TMDB ZIP and the two compressed IMDb files. Place them in `sources/` using the filenames shown in the manifest. Then run `python link_films.py sources --ratings sources/ratings_expanded.tsv.gz`. Use the saved sample and posters to reproduce the results in this package. Source updates may change matches and vote counts.

## Human Validation

Rate 20 calibration posters together, then have each rater independently score the same 160 posters. During independent scoring, review the images only and keep the outcomes, automatically computed feature scores, and other raters' scores hidden. After scoring, run `python validate_annotations.py`. Compare the fourth feature and its baseline using the same 124 validation posters for which that feature is defined.

| Score | Spatial concentration of detail | Clarity of the focal face |
| --- | --- | --- |
| 1 | Very little clear detail, or detail is distributed evenly. | There is no clear face, or the face is too small to serve as a focal point. |
| 2 | Detail is spread across most of the poster, with weak local clustering. | Several faces are equally prominent, or the only face is relatively small. |
| 3 | Several areas contain substantial detail but are spread apart. | One face is somewhat dominant, with nearby elements competing for attention. |
| 4 | Most detail is concentrated in a few neighboring areas. | One face stands out clearly, with few competing elements. |
| 5 | Detail is concentrated in a very small area, with little visual activity elsewhere. | One face immediately draws attention as the main focal point. |

Record representative disagreements involving typography, occlusion, cropping, or stylized faces. Calculate weighted kappa and the Spearman correlation between the features and median human scores. Compare each feature with its baseline on the same set of posters.

## Sources and Definitions

- Box office data come from the `HollywoodMovies2018` and `HollywoodMovies` tables in Lock5Data 4.0.1. The source reports gross in millions of U.S. dollars, and the analysis tables convert it to U.S. dollars. The inclusion criteria differ between the earlier table and the 2019–2023 table. The latter covers films that had grossed at least $100,000 domestically by February 2025. [Lock5Data](https://doi.org/10.32614/CRAN.package.Lock5Data)
- Box Office Mojo defines domestic box office as the United States and Canada, with theater counts referring to theater locations. The quality check excluded *Tenet* because its reported nonstandard opening window included earlier Canadian screenings and holiday grosses. [Box Office Mojo definitions](https://www.boxofficemojo.com/article/ed3547792388/) · [Opening-window record](https://www.cbsnews.com/news/tenet-box-office-20-million-opening-weekend/)
- Film metadata, credits, and default poster paths come from Alan Vourc’h's Kaggle archive (version 1089), which draws on TMDB. Poster files were retrieved through the public `w342` image paths. [Kaggle dataset](https://www.kaggle.com/datasets/alanvourch/tmdb-movies-daily-updates) · [TMDB image documentation](https://developer.themoviedb.org/docs/image-basics)
- IMDb title IDs and vote counts come from the official non-commercial datasets. The vote counts are from the December 11, 2026 snapshot. Information courtesy of IMDb (https://www.imdb.com). Used with permission. [IMDb dataset documentation](https://developer.imdb.com/non-commercial-datasets/)
- Poster images and associated metadata are sourced from TMDB for course research. This product uses the TMDB API but is not endorsed or certified by TMDB.
