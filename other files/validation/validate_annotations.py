"""Validate each construct against independent human ratings."""
from itertools import combinations
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT.parents[1] / "Data/processed/film_sample_features.csv"
KEYS = ["annotation_id", "poster_file"]
CONSTRUCTS = {
    "detail_concentration": ("detail_concentration_1_to_5", "canny_edge_fraction"),
    "detail_spatial_compactness": ("detail_concentration_1_to_5", "canny_edge_fraction"),
    "face_area_gap": ("face_dominance_1_to_5", "dominant_face_area_share"),
    "face_surround_detail_contrast": ("face_dominance_1_to_5", "dominant_face_area_share"),
}


def read_coder(number):
    path = ROOT / f"annotation_coder_{number}.csv"
    all_rows = pd.read_csv(path)
    rows = all_rows[all_rows["split"].eq("holdout")].copy()
    if len(rows) != 160 or not rows["annotation_id"].is_unique:
        raise ValueError(f"{path.name}: expected 160 unique holdout rows")
    rename = {}
    for score, _ in CONSTRUCTS.values():
        if not rows[score].isin(range(1, 6)).all():
            raise ValueError(f"{path.name}: fill all holdout values in {score} with integers 1–5")
        rename[score] = f"{score}_{number}"
    rename["notes"] = f"notes_{number}"
    return rows[KEYS + list(rename)].rename(columns=rename)


def main():
    try:
        rated = read_coder(1).merge(read_coder(2), on=KEYS, validate="one_to_one")
        rated = rated.merge(read_coder(3), on=KEYS, validate="one_to_one")
    except ValueError as error:
        raise SystemExit(str(error)) from error
    if len(rated) != 160:
        raise SystemExit("All three coders must rate the same 160 held-out posters.")
    features = pd.read_csv(SAMPLE)
    matched = rated.merge(features, on="poster_file", validate="one_to_one")
    if len(matched) != 160:
        raise SystemExit("Some annotation records did not match the poster feature file.")

    results, cases, examples = [], [], []
    for measure, (score, baseline) in CONSTRUCTS.items():
        valid = matched.dropna(subset=[measure, baseline])
        cols = [f"{score}_{i}" for i in (1, 2, 3)]
        pairs = [(i, j, cohen_kappa_score(valid[cols[i]], valid[cols[j]],
                                        labels=list(range(1, 6)), weights="quadratic"))
                 for i, j in combinations(range(3), 2)]
        consensus = valid[cols].median(axis=1)
        rho = spearmanr(consensus, valid[measure]).statistic
        rho_base = spearmanr(consensus, valid[baseline]).statistic
        kappa = sum(pair[2] for pair in pairs) / 3
        results.append({"feature": measure, "n": len(valid), "baseline": baseline,
                        **{f"kappa_{i+1}_{j+1}": k for i, j, k in pairs},
                        "mean_kappa": kappa, "rho_feature": rho, "rho_baseline": rho_base,
                        "rho_difference": rho - rho_base,
                        "passes_prespecified_thresholds": bool(kappa >= .60 and rho >= .40)})
        ranked = valid[KEYS + [measure, baseline, *cols, "notes_1", "notes_2", "notes_3"]].copy()
        ranked["human_median"] = consensus
        ranked["signed_rank_gap"] = valid[measure].rank(pct=True) - consensus.rank(pct=True)
        ranked["absolute_rank_gap"] = ranked["signed_rank_gap"].abs()
        ranked["feature"] = measure
        ranked["team_review"] = ""
        cases.append(ranked.sort_values(["absolute_rank_gap", "annotation_id"],
                                        ascending=[False, True]).head(10))
        ordered = ranked.sort_values([measure, "annotation_id"])
        examples.extend([ordered.head(3).assign(example_group="low"),
                         ordered.tail(3).assign(example_group="high")])

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    pd.DataFrame(results).to_csv(out / "validation_summary.csv", index=False)
    pd.concat(cases).to_csv(out / "validation_disagreements.csv", index=False)
    pd.concat(examples).to_csv(out / "validation_high_low_examples.csv", index=False)
    print("Saved validation evidence. Check the sample size for each feature before interpreting it.")


if __name__ == "__main__":
    main()
