"""Draw a fixed, year-balanced blind scoring set from eligible downloaded posters."""
from hashlib import sha256
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT.parents[1] / "Data/processed/film_sample_features.csv"
SALT = "team-6-expanded-proposal-2026-12-11"


def rank(label):
    return sha256(f"{SALT}/{label}".encode()).hexdigest()


def main():
    sample = pd.read_csv(SAMPLE)
    sample = sample.loc[sample.comparable_opening_window].copy()
    sample["sort_key"] = sample.imdb_id.map(rank)
    rows = []
    years = sorted(sample.release_year.unique())
    for index, year in enumerate(years):
        group = sample.loc[sample.release_year.eq(year)].sort_values("sort_key")
        calibration_count = 20 // len(years) + (index < 20 % len(years))
        holdout_count = 160 // len(years) + (index < 160 % len(years))
        chosen = group.head(calibration_count + holdout_count)
        for number, poster in enumerate(chosen.itertuples(index=False)):
            rows.append({
                "split": "calibration" if number < calibration_count else "holdout",
                "poster_file": poster.poster_file, "detail_concentration_1_to_5": "",
                "face_dominance_1_to_5": "", "notes": "",
            })
    rows.sort(key=lambda row: (row["split"] != "calibration", rank("sheet/" + row["poster_file"])))
    sheets = pd.DataFrame(rows)
    assert len(sheets) == 180 and sheets.poster_file.is_unique
    sheets.insert(0, "annotation_id", [f"A{i:03}" for i in range(1, len(sheets) + 1)])
    for index in (1, 2, 3):
        target = ROOT / f"annotation_coder_{index}.csv"
        if not target.exists():
            sheets.to_csv(target, index=False)
    joined = sheets.merge(sample, on="poster_file", validate="one_to_one")
    print(joined.groupby("split").agg(
        posters=("annotation_id", "size"),
        feature_four_defined=("four_features_available", "sum"),
    ).to_string())


if __name__ == "__main__":
    main()
