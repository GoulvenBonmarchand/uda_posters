"""Estimate paired opening-gross and IMDb-vote models on the expanded film sample."""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
FEATURES = [
    "detail_concentration", "detail_spatial_compactness",
    "face_area_gap", "face_surround_detail_contrast",
]


def regression_data(matched):
    data = matched.assign(
        log_opening_gross=np.log(matched.opening_gross_usd),
        log_imdb_votes=np.log1p(matched.imdb_num_votes),
        log_theaters=np.log(matched.opening_theaters),
        budget_missing=matched.budget_usd.isna().astype(int),
        lead_missing=matched.prior_lead_credits.isna().astype(int),
        log_lead_credits=np.log1p(matched.prior_lead_credits.fillna(0)),
    )
    log_budget = np.log(data.budget_usd)
    year_median = log_budget.groupby(data.release_year).transform("median")
    data["log_budget"] = log_budget.fillna(year_median).fillna(log_budget.median())
    assert np.isfinite(data[["log_opening_gross", "log_imdb_votes", "log_theaters",
                             "log_budget", "runtime_minutes", "log_lead_credits"]]).all().all()
    return data


def predictors(data, features, step):
    terms = [data[features]]
    if step >= 2:
        genres = data.genres.str.get_dummies(sep=", ").add_prefix("genre_")
        counts = genres.sum()
        genres = genres.loc[:, counts.between(10, len(data) - 10)]
        years = pd.get_dummies(data.release_year, prefix="year", drop_first=True, dtype=float)
        controls = data[["log_budget", "budget_missing", "runtime_minutes", "log_lead_credits", "lead_missing"]]
        controls = controls.loc[:, controls.nunique() > 1]
        terms.extend([genres, years, controls])
    if step >= 3:
        terms.append(data[["log_theaters"]])
    if step == 4:
        distributor = data.distributor.fillna("").str.casefold().str.replace(r"[^a-z0-9]+", "", regex=True)
        major = distributor.value_counts()
        major = major[major.ge(20) & major.index.to_series().ne("")].index
        groups = distributor.where(distributor.isin(major), "other")
        terms.append(pd.get_dummies(groups, prefix="distributor", drop_first=True, dtype=float))
    x = sm.add_constant(pd.concat(terms, axis=1).astype(float), has_constant="add")
    if np.linalg.matrix_rank(x) < x.shape[1]:
        raise ValueError("Regression design has linearly dependent controls.")
    return x


def estimate(data, outcome, features, step, sample, adjusted_family=False):
    x = predictors(data, features, step)
    model = sm.OLS(data[outcome], x, missing="raise").fit(cov_type="HC3", use_t=True)
    coef = model.params.loc[features]
    low, high = model.conf_int().loc[features].to_numpy().T
    pvals = model.pvalues.loc[features]
    assert np.isfinite(np.r_[coef, low, high, pvals]).all()
    as_percent = outcome != "standardized_outcome_difference"
    return pd.DataFrame({
        "sample": sample, "step": step, "outcome": outcome, "feature": features,
        "n": len(data), "coefficient": coef, "ci_low": low, "ci_high": high,
        "pct_difference": 100 * np.expm1(coef) if as_percent else np.nan,
        "pct_ci_low": 100 * np.expm1(low) if as_percent else np.nan,
        "pct_ci_high": 100 * np.expm1(high) if as_percent else np.nan,
        "p_value": pvals,
        "holm_p": multipletests(pvals, method="holm")[1] if adjusted_family else np.nan,
        "r_squared": model.rsquared,
    })


def models(data):
    complete = data.dropna(subset=FEATURES).copy()
    primary = complete.loc[complete.budget_usd.notna()]
    means = primary[FEATURES].mean()
    scale = primary[FEATURES].std(ddof=0)
    assert (scale > 0).all()
    standardized = data.copy()
    standardized[FEATURES] = (standardized[FEATURES] - means) / scale
    expanded = standardized.dropna(subset=FEATURES)
    complete = expanded.loc[expanded.budget_usd.notna()].copy()
    outcomes = ["log_opening_gross", "log_imdb_votes"]
    blocks = [
        estimate(complete, outcome, FEATURES, step, "common_four_features", step == 3)
        for outcome in outcomes for step in (1, 2, 3)
    ]
    z = (complete[outcomes] - complete[outcomes].mean()) / complete[outcomes].std(ddof=0)
    complete["standardized_outcome_difference"] = z.log_opening_gross - z.log_imdb_votes
    blocks.append(estimate(complete, "standardized_outcome_difference", FEATURES, 3,
                           "common_four_features", True))
    checks = (
        ("wide_openings_600_or_more", complete[complete.opening_theaters.ge(600)], FEATURES, 3),
        ("without_2020_2021", complete[~complete.release_year.isin([2020, 2021])], FEATURES, 3),
        ("including_missing_budgets", expanded, FEATURES, 3),
        ("with_distributor_groups", complete, FEATURES, 4),
        ("larger_first_three_features", standardized.dropna(subset=FEATURES[:3] + ["budget_usd"]), FEATURES[:3], 3),
    )
    for name, sample, features, step in checks:
        blocks.extend(estimate(sample, outcome, features, step, name) for outcome in outcomes)
    results = pd.concat(blocks, ignore_index=True)
    results.to_csv(OUT / "regression_results.csv", index=False)
    complete[FEATURES].corr(method="spearman").to_csv(OUT / "feature_spearman.csv")
    return complete, results


def main():
    OUT.mkdir(exist_ok=True)
    films = pd.read_csv(ROOT / "film_sample.csv")
    features = pd.read_csv(ROOT / "poster_features.csv")
    assert films.imdb_id.is_unique and films.tmdb_id.is_unique
    matched = films.merge(features, on="imdb_id", validate="one_to_one")
    assert len(matched) == len(films) == len(features)
    assert matched[FEATURES[:3]].notna().all().all()
    assert matched.loc[matched.face_count.eq(0), "face_surround_detail_contrast"].isna().all()
    assert matched.poster_sha256.str.fullmatch(r"[a-f0-9]{64}").all()
    assert (matched.opening_gross_usd > 0).all() and (matched.opening_theaters > 0).all()
    exclusions = pd.read_csv(OUT / "window_exclusions.csv")
    matched["comparable_opening_window"] = ~matched.imdb_id.isin(exclusions.imdb_id)
    analysis = matched.loc[matched.comparable_opening_window].copy()
    complete, results = models(regression_data(analysis))
    matched["four_features_available"] = matched[FEATURES].notna().all(axis=1)
    matched["in_common_models"] = matched.imdb_id.isin(complete.imdb_id)
    columns = [
        "imdb_id", "tmdb_id", "title", "release_year", "archive_title", "archive", "genres",
        "opening_gross_usd", "opening_theaters", "imdb_num_votes", "distributor", "budget_usd",
        "budget_source", "runtime_minutes", "lead_cast_name", "prior_lead_credits", "poster_file",
        "poster_url", "poster_sha256", "four_features_available", "comparable_opening_window",
        "in_common_models", *FEATURES,
    ]
    matched[columns].to_csv(OUT / "analysis_dataset.csv", index=False)
    groups = {
        "archived_opening_records": pd.read_csv(OUT / "title_match_audit.csv"),
        "id_verified_metadata_matches": pd.read_csv(ROOT / "linked_films.csv"),
        "posters_downloaded_and_usable": matched,
        "posters_and_comparable_openings": analysis,
        "four_features_and_both_outcomes": analysis.dropna(subset=FEATURES),
        "primary_model_films": complete,
        "wide_openings_common_sample": complete.loc[complete.opening_theaters.ge(600)],
    }
    coverage = pd.DataFrame({name: frame.groupby("release_year").size() for name, frame in groups.items()
                             }).fillna(0).astype(int).rename_axis("release_year")
    coverage.to_csv(OUT / "coverage_by_year.csv")
    print(coverage.to_string())
    print(coverage.sum().to_string())
    shown = ["sample", "outcome", "feature", "n", "pct_difference", "pct_ci_low", "pct_ci_high",
             "coefficient", "ci_low", "ci_high", "holm_p"]
    print(results.loc[results.step.ge(3), shown].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
