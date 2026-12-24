"""Recheck linked input rows, file hashes, sample counts, and HC3 in the paired models."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from analyze_outcomes import FEATURES, predictors, regression_data

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"


def verify_images(data):
    for row in data.itertuples(index=False):
        path = ROOT / row.poster_file
        assert sha256(path.read_bytes()).hexdigest() == row.poster_sha256, row.imdb_id


def independently_fit(x, y):
    x = x.to_numpy(dtype=float)
    y = y.to_numpy(dtype=float)
    coefficients, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    assert rank == x.shape[1]
    inverse = np.linalg.pinv(x)
    leverage = np.sum(x * inverse.T, axis=1)
    adjusted_residuals = (y - x @ coefficients) / (1 - leverage)
    standard_errors = np.sqrt(np.sum((inverse * adjusted_residuals) ** 2, axis=1))
    critical = t.ppf(.975, len(y) - rank)
    p = 2 * t.sf(np.abs(coefficients / standard_errors), len(y) - rank)
    return coefficients, coefficients - critical * standard_errors, coefficients + critical * standard_errors, p


def verify_estimates(sample):
    observations = regression_data(sample)
    observations[FEATURES] = (
        (observations[FEATURES] - observations[FEATURES].mean())
        / observations[FEATURES].std(ddof=0)
    )
    ycols = ["log_opening_gross", "log_imdb_votes"]
    y = observations[ycols]
    scaled = (y - y.mean()) / y.std(ddof=0)
    observations["standardized_outcome_difference"] = scaled.iloc[:, 0] - scaled.iloc[:, 1]
    results = pd.read_csv(OUT / "regression_results.csv")
    x = predictors(observations, FEATURES, 3)
    positions = x.columns.get_indexer(FEATURES)
    for outcome in [*ycols, "standardized_outcome_difference"]:
        reported = results.loc[
            results["sample"].eq("common_four_features")
            & results.step.eq(3) & results.outcome.eq(outcome)
        ].set_index("feature").loc[FEATURES]
        coefficient, low, high, p = independently_fit(x, observations[outcome])
        for name, values in zip(["coefficient", "ci_low", "ci_high", "p_value"],
                                [coefficient, low, high, p]):
            np.testing.assert_allclose(reported[name], values[positions], rtol=1e-7, atol=1e-10)
        order = np.argsort(p[positions])
        adjusted = p[positions][order] * np.arange(len(FEATURES), 0, -1)
        holm = np.minimum(1, np.maximum.accumulate(adjusted))[np.argsort(order)]
        np.testing.assert_allclose(reported.holm_p, holm, rtol=1e-7, atol=1e-10)


def main():
    data = pd.read_csv(OUT / "analysis_dataset.csv")
    audit = pd.read_csv(OUT / "title_match_audit.csv")
    source = audit.loc[audit.match_status.eq("metadata_eligible")].set_index("imdb_id").loc[data.imdb_id]
    assert len(audit) == 2139 and audit.opening_row_id.is_unique
    assert data.imdb_id.is_unique and data.tmdb_id.is_unique and data.poster_sha256.is_unique
    for name in ["opening_gross_usd", "opening_theaters", "release_year", "tmdb_id"]:
        np.testing.assert_array_equal(data[name], source[name])
    assert data.opening_gross_usd.gt(0).all() and data.opening_theaters.gt(0).all()
    assert data.imdb_num_votes.gt(0).all()
    assert data.detail_concentration.between(0, 1).all() and data.face_area_gap.between(0, 1).all()
    assert data.face_surround_detail_contrast.dropna().between(-1, 1).all()
    assert data.four_features_available.eq(data[FEATURES].notna().all(axis=1)).all()
    assert data.in_common_models.eq(data.four_features_available & data.comparable_opening_window & data.budget_usd.notna()).all()
    audit2 = pd.read_csv(OUT / "box_office_spot_checks.csv")
    assert len(audit2) == 29 and audit2.release_year.nunique() == 12
    assert audit2.archive_venue_matches.all() and audit2.archive_gross_within_5000.all()
    complete = data.loc[data.in_common_models].copy()
    assert len(complete) == pd.read_csv(OUT / "coverage_by_year.csv").primary_model_films.sum()
    verify_images(data)
    verify_estimates(complete)
    for codernum in (1, 2, 3):
        rows = pd.read_csv(ROOT / f"annotation_coder_{codernum}.csv")
        assert rows.split.value_counts().to_dict() == {"holdout": 160, "calibration": 20}
        assert rows.poster_file.is_unique and set(rows.poster_file).issubset(data.poster_file)
    print(f"Verified {len(data)} image hashes and linked inputs, 29 external box-office comparisons,")
    print(f"and the primary and paired HC3 models on {len(complete)} complete cases.")


if __name__ == "__main__":
    main()
