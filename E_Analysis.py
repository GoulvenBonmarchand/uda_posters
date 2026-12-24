# %% [markdown]
# # Team 6 · Poster design and audience response

# **E · Regression analysis and reproducibility**

# Run in order from the project directory. Start with the film and feature handoff. Every table and figure uses this run's estimates.

# %% [markdown]
# ## 01 · Verify the input files

# %%
import sys, os, hashlib, subprocess
from pathlib import Path

for k in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"]:
    os.environ[k] = "1"
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from threadpoolctl import threadpool_limits

if not __debug__:
    raise RuntimeError("Assertions required")
notebook = "__file__" not in globals()
ROOT = Path.cwd() if notebook else Path(__file__).resolve().parent
INPUT = ROOT / "inputs"
O = ROOT / "results"
O.mkdir(exist_ok=True)
REBUILD_POSTERS = False if notebook else "--posters" in sys.argv[1:]
if not notebook and sys.argv[1:] not in ([], ["--posters"]):
    raise SystemExit("Usage: python E_Analysis.py [--posters]")
manifest = "inputs.sha256" if REBUILD_POSTERS else "tables.sha256"
entries = (ROOT / manifest).read_text().splitlines()
for record in entries:
    digest, path = record.split("  ", 1)
    if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
        raise ValueError("Input checksum mismatch: " + path)
print("Verified files:", len(entries))
if REBUILD_POSTERS:
    subprocess.run([sys.executable, str(ROOT / "code" / "rebuild.py")], check=True)


def read(name):
    return pd.read_csv(INPUT / (name + ".csv"))


def result(name):
    return pd.read_csv(O / (name + ".csv"))


def show(name, cols=None):
    t = result(name)
    print(
        (t if cols is None else t[cols]).to_string(
            index=False, float_format=lambda x: f"{x:.6g}"
        )
    )

# %% [markdown]
# ## 02 · Reconstruct the analysis table

# Check the budget change against both film snapshots. Join only the seven measured image fields. Recompute all inclusion flags before comparing them with the supplied table.

# %%
F = [
    "detail_concentration",
    "detail_spatial_compactness",
    "face_area_gap",
    "face_surround_detail_contrast",
]
measures = F + ["canny_edge_fraction", "dominant_face_area_share", "face_count"]


def keyed(name):
    return read(name).set_index("imdb_id", verify_integrity=True).sort_index()


raw = keyed("film_sample")
final = keyed("film_sample_final")
changes = raw.compare(final)
assert changes.index.tolist() == ["tt2531318"]
assert (
    raw.loc["tt2531318", "budget_usd"] == 5 and final.loc["tt2531318", "budget_usd"] == 5000000
)
assert set(changes.columns.get_level_values(0)) == {"budget_usd", "budget_source"}
changes.to_csv(O / "revision.csv")
print(changes.to_string())
linked = keyed("linked_films")
pd.testing.assert_frame_equal(raw[linked.columns], linked.loc[raw.index])
supplied = keyed("film_sample_features")
assert final.index.equals(supplied.index)
frame = final.join(supplied[measures], validate="one_to_one")
frame["comparable_opening_window"] = ~frame.index.isin(read("window_exclusions").imdb_id)
frame["four_features_available"] = frame[F].notna().all(axis=1)
frame["in_common_models"] = (
    frame.comparable_opening_window
    & frame.four_features_available
    & frame.budget_usd.gt(0)
    & frame.opening_gross_usd.gt(0)
    & frame.imdb_num_votes.ge(0)
)
pd.testing.assert_frame_equal(frame, supplied)
frame.to_csv(O / "film_sample_features.csv")
print("Film records:", len(frame))

# %% [markdown]
# ## 03 · Eligibility, log outcomes and scaling

# Standardize the four features with main-sample means and population SDs. The expanded sample uses year-specific median log budgets and a missingness flag.

# %%
Y = ["log_opening_gross", "log_imdb_votes"]
PAIR = "gross_minus_votes_sd"
QA = []
RES, FIT, FULL, ROWS, INFL = [], [], [], [], []
WIDE, PRE, EXTRA = "600+ theaters", "Excluding 2020-2021", "Including missing budgets"
KEY = "tt2531318"


def check(name, a, b, tol=1e-8):
    np.testing.assert_allclose(a, b, rtol=0, atol=tol, equal_nan=True, err_msg=name)
    QA.append([name, np.nanmax(np.abs(np.asarray(a) - np.asarray(b))), tol])


def prepare():
    a = pd.read_csv(O / "film_sample_features.csv", index_col="imdb_id")
    assert (
        a.index.is_unique and a.opening_gross_usd.gt(0).all() and a.imdb_num_votes.gt(0).all()
    )
    assert a.opening_theaters.gt(0).all() and a.budget_usd.dropna().gt(0).all()
    assert a[F[:3]].notna().all().all() and a[F[3]].isna().equals(a.face_count.eq(0))
    d = a.loc[a.comparable_opening_window].copy()
    d[Y[0]], d[Y[1]] = np.log(d.opening_gross_usd), np.log1p(d.imdb_num_votes)
    d["log_theaters"] = np.log(d.opening_theaters)
    d["log_lead"] = np.log1p(d.prior_lead_credits.fillna(0))
    d["lead_missing"] = d.prior_lead_credits.isna().astype(int)
    d["budget_missing"] = d.budget_usd.isna().astype(int)
    logb = np.log(d.budget_usd)
    d["log_budget"] = logb.fillna(logb.groupby(d.release_year).transform("median")).fillna(
        logb.median()
    )
    m = d.loc[d.in_common_models].copy()
    assert (len(a), len(d), sum(d.four_features_available), len(m)) == (1523, 1522, 1233, 1037)
    assert m.index.equals(d.dropna(subset=F + ["budget_usd"]).index)
    flow = [
        ("Opening records", len(read("title_match_audit"))),
        ("Eligible links", len(read("linked_films"))),
        ("Verified images", len(a)),
        ("Comparable openings", len(d)),
        ("All four features", d.four_features_available.sum()),
        ("Budget observed", len(m)),
    ]
    pd.DataFrame(flow, columns=["stage", "films"]).to_csv(O / "sample_flow.csv", index=False)
    d["group"] = np.select(
        [d.in_common_models, d.four_features_available], ["Main", "Missing budget"], "No face"
    )
    d.groupby("group").agg(
        n=("title", "size"),
        budget_observed=("budget_usd", "count"),
        median_theaters=("opening_theaters", "median"),
        median_gross=("opening_gross_usd", "median"),
        median_votes=("imdb_num_votes", "median"),
    ).to_csv(O / "selection.csv")
    m.groupby("budget_source").size().to_csv(O / "budget_sources.csv")
    cols = (
        F
        + Y
        + [
            "opening_gross_usd",
            "imdb_num_votes",
            "opening_theaters",
            "budget_usd",
            "runtime_minutes",
            "prior_lead_credits",
        ]
    )
    desc = m[cols].describe().T
    desc["sd_population"] = m[cols].std(ddof=0)
    desc.to_csv(O / "main_descriptives.csv")
    m[F + Y + ["log_theaters"]].corr(method="spearman").to_csv(O / "spearman.csv")
    d.to_csv(O / "comparable_films.csv")
    d[F] = (d[F] - m[F].mean()) / m[F].std(ddof=0)
    d[PAIR] = ((d[Y] - m[Y].mean()) / m[Y].std(ddof=0)).eval(Y[0] + " - " + Y[1])
    d.attrs["scales"] = m[Y].std(ddof=0).to_dict()
    return d, d[d.in_common_models].copy()


d, m = prepare()
m.to_csv(O / "main_sample.csv")
d.to_csv(O / "standardized_sample.csv")
show("sample_flow")
show("selection")
print(result("main_descriptives").iloc[:4, [0, 2, -1]].to_string(index=False))

# %% [markdown]
# ## 04 · Design matrices

# M1 includes all four scores. M2 adds genres, years, log production budget, runtime and log prior credits. M3 adds log opening theaters. Save each matrix with its IMDb IDs.

# %%
def matrix(d, step, terms, option, genre_set=None):
    x = d[terms].copy()
    if step >= 2:
        g = d.genres.str.get_dummies(sep=", ")
        if genre_set is None:
            g = g.loc[:, g.sum().between(10, len(d) - 10)]
        else:
            g = g.reindex(columns=genre_set, fill_value=0)
            assert g.sum().between(2, len(d) - 2).all()
        g = g.add_prefix("genre_")
        years = pd.get_dummies(d.release_year, prefix="year", drop_first=True)
        c = d[["log_budget", "runtime_minutes", "log_lead", "budget_missing", "lead_missing"]]
        x = pd.concat([x, g, years, c.loc[:, c.nunique() > 1]], axis=1)
    if step == 3:
        x["log_theaters"] = d.log_theaters
    if option in ("curve","combined"):
        h = d.log_theaters - d.log_theaters.mean()
        x["reach2"], x["reach3"] = h**2, h**3
    if option in ("distributor","combined"):
        s = d.distributor
        v = s.where(s.map(s.value_counts()) >= 10, "Other")
        x = x.join(pd.get_dummies(v, prefix="label").drop(columns="label_Other"))
    if option == "age":
        x = x.join(pd.get_dummies(d.age_rating, prefix="rating").drop(columns="rating_PG-13"))
    if option == "benchmarks":
        x = x.join(d[["canny_edge_fraction", "dominant_face_area_share"]])
    return sm.add_constant(x.astype(float))


for stage in (1, 2, 3):
    design = matrix(m, stage, F, "")
    design.to_csv(O / f"design_M{stage}.csv")
    print(f"M{stage}: {design.shape[0]} films, {design.shape[1]} columns")
print(design.columns.tolist())

# %% [markdown]
# ## 05 · Regression and inference

# Use OLS with HC3 standard errors and t tests. Independently check the estimates with QR decomposition. Adjust each four-score M3 family using Holm's method. Percentage comparisons use 100 × (exp(b) − 1).

# %%
def run(d, name="Main", step=3, terms=F, option="", paired=False, genre_set=None):
    x = matrix(d, step, terms, option, genre_set)
    # A singleton dummy fits that film exactly. Project it out before HC3.
    # Other slopes, df and residuals on non-singletons are unchanged by FWL.
    single = x.get("lead_missing", pd.Series(0, index=x.index)).eq(1)
    isolate = single.sum() == 1
    xr = x.loc[~single].drop(columns="lead_missing") if isolate else x
    assert np.isfinite(xr).all().all() and np.linalg.matrix_rank(xr) == xr.shape[1]
    q, r = np.linalg.qr(xr.to_numpy(), mode="reduced")
    proj = np.linalg.solve(r, q.T)
    lev = np.sum(q * q, axis=1)
    assert lev.max() < 0.999999
    ROWS.append(
        pd.DataFrame(
            dict(sample=name, step=step, imdb_id=d.index, isolated=single.values & isolate)
        )
    )
    if name == "Main" and step == 3:
        x.join(d[Y + [PAIR]]).to_csv(O / "main_design.csv")
        pd.Series(
            {f: 1 / (1 - sm.OLS(x[f], x.drop(columns=f)).fit().rsquared) for f in F}, name="VIF"
        ).to_csv(O / "feature_vif.csv")
    models = {}
    for y in Y + ([PAIR] if paired else []):
        yy = d.loc[xr.index, y]
        model = sm.OLS(yy, xr, missing="raise").fit(cov_type="HC3", use_t=True)
        models[y] = model
        tag = f"{name} M{step} {y}"
        # A second calculation uses QR, explicit leverage and the sandwich formula.
        b = proj @ yy.values
        e = yy.values - xr.values @ b
        adj = proj * (e / (1 - lev))
        se = np.sqrt((adj**2).sum(axis=1))
        check(tag + " coefficients", b, model.params)
        check(tag + " HC3 SE", se, model.bse)
        tcrit = stats.t.ppf(0.975, model.df_resid)
        check(
            tag + " intervals",
            np.column_stack((b - tcrit * se, b + tcrit * se)),
            model.conf_int(),
        )
        check(tag + " p", 2 * stats.t.sf(abs(b / se), model.df_resid), model.pvalues)
        if isolate:
            direct = sm.OLS(d[y], x).fit()
            check(tag + " singleton slopes", model.params, direct.params[xr.columns])
            assert model.df_resid == direct.df_resid
        r2 = 1 - model.ssr / np.sum((d[y] - d[y].mean()) ** 2)
        ar = 1 - (1 - r2) * (len(d) - 1) / model.df_resid
        info = dict(sample=name, step=step, outcome=y, n=len(d), r2=r2, adjusted_r2=ar)
        wald = np.nan
        if terms:
            joint = model.f_test(np.eye(len(b))[[xr.columns.get_loc(f) for f in terms]])
            wald = float(joint.pvalue)
        FIT.append(
            dict(
                **info,
                n_effective=len(xr),
                parameters=x.shape[1],
                df=int(model.df_resid),
                joint_feature_p=wald,
                max_effective_leverage=lev.max(),
            )
        )
        ci = model.conf_int()
        table = pd.DataFrame(
            dict(beta=model.params, se_hc3=model.bse, low=ci[0], high=ci[1], p=model.pvalues)
        )
        if isolate:
            table.loc["lead_missing", "beta"] = direct.params["lead_missing"]
        FULL.append(table.rename_axis("term").reset_index().assign(**info))
        if terms:
            t = table.loc[terms].copy()
            if step == 3 and len(terms) == 4:
                t["holm_p"] = multipletests(t.p, method="holm")[1]
                rank = t.p.sort_values()
                manual = (rank * np.arange(4, 0, -1)).cummax().clip(upper=1)
                check(tag + " Holm", manual.loc[terms], t.holm_p)
            if y != PAIR:
                for field in ["beta", "low", "high"]:
                    t[field + "_pct"] = 100 * np.expm1(t[field])
            RES.append(t.rename_axis("feature").reset_index().assign(**info))
        if name == "Main" and step == 3:
            influence = d[["title", "release_year"]].copy()
            influence["outcome"], influence["fitted"], influence["residual"] = (
                y,
                model.fittedvalues,
                model.resid,
            )
            influence["leverage"] = lev
            influence["cook_d"] = model.get_influence().cooks_distance[0]
            for f in F:
                j = xr.columns.get_loc(f)
                influence["delete_" + f] = b[j] - adj[j]
            INFL.append(influence)
    if paired:
        delta = (
            models[Y[0]].params / d.attrs["scales"][Y[0]]
            - models[Y[1]].params / d.attrs["scales"][Y[1]]
        )
        check(name + " pairing", delta[terms], models[PAIR].params[terms])
    return models

# %% [markdown]
# ## 06 · Main regressions and controls-only model

# The paired equation uses standardized gross minus standardized participation for the same films.

# %%
QA, RES, FIT, FULL, ROWS, INFL = [], [], [], [], [], []
for step in [1, 2, 3]:
    run(m, step=step, paired=step == 3)
run(m, "Controls only", terms=[])

print(
    pd.DataFrame(FIT)[
        ["sample", "step", "outcome", "n", "r2", "adjusted_r2", "joint_feature_p"]
    ]
    .round(6)
    .to_string(index=False)
)

# %% [markdown]
# ## 07 · Sample restrictions and alternative specifications

# Check release width, pandemic years, budget coverage, nonlinear reach, distributor, image benchmarks and the corrected record.

# %%
run(m[m.opening_theaters >= 600], WIDE, paired=True)
run(m[~m.release_year.isin([2020, 2021])], PRE, paired=True)
run(d[d.four_features_available], EXTRA)
run(d[d.four_features_available & d.lead_missing.eq(0)], "Complete lead records")
g = m.genres.str.get_dummies(sep=", ")
locked = g.columns[g.sum().between(10, len(m) - 10)]
run(m.drop(index=KEY), "Omit corrected film", paired=True, genre_set=locked)
run(m.drop(index=KEY), "Omit film and reselect genres", paired=True)
for frame, label in [
    (m[m.opening_theaters >= 600], WIDE),
    (m[~m.release_year.isin([2020, 2021])], PRE),
    (d[d.four_features_available], EXTRA),
]:
    if (
        frame.genres.str.get_dummies(sep=", ").reindex(columns=locked, fill_value=0).sum().min()
        >= 2
    ):
        run(frame, "Fixed genres - " + label, paired=True, genre_set=locked)
old = m.copy()
old.loc[KEY, "log_budget"] = np.log(
    read("film_sample").set_index("imdb_id").loc[KEY, "budget_usd"]
)
run(old, "Archived budget audit", paired=True)
# Extended comparisons keep the response and the SD units fixed.
run(m, "Distributor and cubic reach", option="combined", paired=True)
rating_archive = read("HollywoodMovies2019_2023")
rating_archive.index += len(read("HollywoodMovies2018")) + 1
recent = m[m.release_year >= 2019].copy()
matched = rating_archive.loc[recent.opening_row_id]
assert (matched.Movie.values == recent.archive_title.values).all()
assert (matched.Year.values == recent.release_year.values).all()
assert (matched.TheatersOpen.values == recent.opening_theaters.values).all()
recent["age_rating"] = matched.Rating.values
recent.to_csv(O / "age_link.csv")
rated = recent.dropna(subset=["age_rating"])
assert len(rated) == 276
run(rated, "Rated films")
run(rated, "Rated films plus age", option="age")
run(m, "Cubic reach", option="curve", paired=True)
run(m, "Distributor labels", option="distributor", paired=True)
run(m, "Add both benchmarks", option="benchmarks", paired=True)
run(m, "Three features on main", terms=F[:3])
run(d[d.budget_missing.eq(0)], "Include undetected faces", terms=F[:3])
for f in F:
    run(m, "Only " + f, terms=[f])

print(pd.DataFrame(FIT).groupby("sample", sort=False).n.first().to_string())

# %% [markdown]
# ## 08 · Export every fitted term and film ID

# %%
allres = pd.concat(RES, ignore_index=True)
fit = pd.DataFrame(FIT)
fit.to_csv(O / "fit.csv", index=False)
pd.concat(FULL).to_csv(O / "all_terms.csv", index=False)
pd.concat(ROWS).to_csv(O / "model_membership.csv", index=False)
pd.concat(INFL).to_csv(O / "influence.csv")
allres.to_csv(O / "all_features.csv", index=False)
main = allres[allres["sample"].eq("Main") & allres.outcome.isin(Y)]
paired = allres[allres["sample"].eq("Main") & allres.outcome.eq(PAIR)]
sens = allres[allres["sample"].isin([WIDE, PRE, EXTRA]) & allres.outcome.isin(Y)]
keys = ["sample", "step", "outcome", "feature"]
for table, n, k in [
    (main, "main_models", keys),
    (paired, "paired_comparison", ["feature"]),
    (sens, "robustness_checks", keys),
]:
    table.to_csv(O / (n + ".csv"), index=False)

pd.DataFrame(QA, columns=["check", "max_abs_error", "tolerance"]).to_csv(
    O / "verification.csv", index=False
)
print("Verified", len(QA), "numerical checks across", len(fit), "fits.")


show("main_models", ["outcome", "step", "feature", "beta_pct", "low_pct", "high_pct", "holm_p"])

# %% [markdown]
# ## 09 · Paired bootstrap

# Resample films with both responses together. Recalculate standard deviations within each draw. Retain the original set of predictor columns and record the number of full-rank draws.

# %%
with threadpool_limits(limits=1):

    d = pd.read_csv(O / "main_design.csv", index_col="imdb_id")
    x = d.drop(columns=Y + [PAIR])
    y = d[Y].to_numpy()
    x0 = x.to_numpy()
    js = x.columns.get_indexer(F)
    # Resample entire films, keeping both outcomes and all predictors together.
    # Recompute each SD per draw, retaining the original set of design columns.
    rng = np.random.default_rng(20261217)
    draws = []
    for draw in range(5000):
        i = rng.integers(0, len(d), size=len(d))
        xx, yy = x0[i], y[i]
        z = (yy - yy.mean(axis=0)) / yy.std(axis=0)
        b = np.linalg.lstsq(xx, z[:, 0] - z[:, 1], rcond=None)
        if b[2] == x0.shape[1]:
            draws.append([draw, *list(b[0][js] * xx[:, js].std(axis=0))])
    boot = pd.DataFrame(draws, columns=["replicate"] + F).set_index("replicate")
    assert len(boot) > 4900
    boot.to_csv(O / "paired_draws.csv")
    ci = boot.quantile([0.025, 0.975]).T
    ci.columns = ["pointwise_low", "pointwise_high"]
    ci["valid_draws"] = len(boot)
    ci.to_csv(O / "paired_bootstrap.csv")

show("paired_bootstrap")

# %% [markdown]
# ## 10 · Deletion diagnostics, incremental fit and paired slopes

# Verify extreme leave-one-out results by direct refitting. Compare the paired slope with the difference in standardized slopes.

# %%
diag = pd.read_csv(O / "influence.csv", index_col=0)
rows = []
for outcome in Y + [PAIR]:
    part = diag[diag.outcome == outcome]
    for f in F:
        b = part["delete_" + f]
        for what, i in [("min", b.idxmin()), ("max", b.idxmax())]:
            ok = d.index != i
            direct = np.linalg.lstsq(x0[ok], d.loc[ok, outcome], rcond=None)[0][
                x.columns.get_loc(f)
            ]
            np.testing.assert_allclose(b[i], direct, rtol=0, atol=1e-9)
            rows.append(
                [outcome, f, what, i, b[i], 100 * np.expm1(b[i]) if outcome != PAIR else np.nan]
            )
pd.DataFrame(rows, columns=["outcome", "feature", "bound", "omitted", "slope", "pct"]).to_csv(
    O / "deletion_bounds.csv", index=False
)
fit = pd.read_csv(O / "fit.csv")
delta = fit[(fit.step == 3) & (fit.outcome != PAIR)].pivot(
    index="sample", columns="outcome", values="r2"
)
(delta.loc["Main"] - delta.loc["Controls only"]).rename("added_r2").to_csv(O / "increment.csv")
effects = pd.read_csv(O / "main_models.csv")
e = effects[effects.step == 3].copy()
e["sd_slope"] = e.beta / e.outcome.map(d[Y].std(ddof=0))
e["holm_below_05"] = e.holm_p < 0.05
e.to_csv(O / "figure_values.csv", index=False)
p = pd.read_csv(O / "paired_comparison.csv").set_index("feature")
p[["gross_std", "votes_std"]] = e.pivot(index="feature", columns="outcome", values="sd_slope")[
    Y
]
np.testing.assert_allclose(p.gross_std - p.votes_std, p.beta, atol=1e-10)
p.join(ci).to_csv(O / "paired_details.csv")
# The singleton missing-credit indicator must not change other slopes.
allf = pd.read_csv(O / "all_features.csv")


def only(s):
    return (
        allf[allf["sample"] == s]
        .set_index(["outcome", "feature"])
        .sort_index()[["beta", "se_hc3"]]
    )


np.testing.assert_allclose(
    only("Complete lead records"), only("Including missing budgets"), atol=1e-9
)
# Key numbers in a compact, paste-ready table, with no control-term rows.
clean = e[
    ["outcome", "feature", "n", "beta_pct", "low_pct", "high_pct", "holm_p", "holm_below_05"]
].copy()
clean.outcome = clean.outcome.map({Y[0]: "Opening gross", Y[1]: "IMDb votes + 1"})
clean.feature = clean.feature.map(
    dict(
        zip(
            F,
            [
                "Detail hotspot share",
                "Detail spatial compactness",
                "Dominant-face area gap",
                "Face-to-surround detail contrast",
            ],
        )
    )
)
clean["Difference per SD"] = clean.beta_pct.map(lambda x: f"{x:+.2f}%")
clean["95% CI"] = [f"[{lo:+.2f}%, {hi:+.2f}%]" for lo, hi in zip(clean.low_pct, clean.high_pct)]
def stars(value):
    return "***" if value < .01 else "**" if value < .05 else "*" if value < .10 else ""
clean["Difference per SD"] += clean.holm_p.map(stars)
clean["Holm p"] = clean.holm_p.map(lambda z: f"{z:.4f}")
clean[["outcome", "feature", "n", "Difference per SD", "95% CI", "Holm p"]].to_csv(
    O / "presentation_table.csv", index=False
)
print(
    "Paired bootstrap, independent refits of 24 deletion endpoints and consistency checks passed."
)

show("presentation_table")
show(
    "paired_details",
    ["feature", "gross_std", "votes_std", "beta", "holm_p", "pointwise_low", "pointwise_high"],
)

# %% [markdown]
# ## 11 · Changes after adjustment for opening theaters

# Verify the exact nested OLS identity for the M2 to M3 shift. In image mode, refit the two M3 equations and their paired difference with newly measured scores.

# %%
design = pd.read_csv(O / "main_design.csv", index_col="imdb_id")
x = design.drop(columns=Y + [PAIR])
if REBUILD_POSTERS:
    image = pd.read_csv(ROOT / "image_audit" / "recomputed_sample.csv", index_col="imdb_id")
    cols = image.loc[design.index, F]
    alt = x.copy()
    alt[F] = (cols - cols.mean()) / cols.std(ddof=0)
    rows = []
    for y in Y + [PAIR]:
        results = []
        for u in (x, alt):
            m = sm.OLS(design[y], u).fit(cov_type="HC3", use_t=True)
            a = pd.DataFrame(
                dict(
                    slope=m.params[F],
                    low=m.conf_int().loc[F, 0],
                    high=m.conf_int().loc[F, 1],
                    holm=multipletests(m.pvalues[F], method="holm")[1],
                ),
                index=F,
            )
            if y != PAIR:
                a["percent"] = 100 * np.expm1(a.slope)
            results.append(a)
        orig, rerun = results
        assert orig.holm.lt(0.05).equals(rerun.holm.lt(0.05))
        np.testing.assert_allclose(orig.slope, rerun.slope, rtol=0, atol=1e-6)
        rows.append(
            pd.concat(
                [
                    orig.add_prefix("delivered_"),
                    rerun.add_prefix("extracted_"),
                    (orig - rerun).abs().add_prefix("abs_diff_"),
                ],
                axis=1,
            ).assign(outcome=y)
        )
    pd.concat(rows).rename_axis("feature").to_csv(O / "precision_check.csv")
# Exact OLS identity with nested covariates on a fixed sample.
x2 = x.drop(columns="log_theaters")
z = sm.OLS(x.log_theaters, x2).fit(cov_type="HC3", use_t=True)
shifts = []
for y in Y:
    m2 = sm.OLS(design[y], x2).fit()
    m3 = sm.OLS(design[y], x).fit()
    diff = m2.params[F] - m3.params[F]
    term = z.params[F] * m3.params.log_theaters
    np.testing.assert_allclose(term, diff, atol=1e-10)
    shifts.append(
        pd.DataFrame(
            dict(
                outcome=y,
                log_reach_slope=z.params[F],
                reach_pct=100 * np.expm1(z.params[F]),
                reach_low=100 * np.expm1(z.conf_int().loc[F, 0]),
                reach_high=100 * np.expm1(z.conf_int().loc[F, 1]),
                m3_log_reach_coefficient=m3.params.log_theaters,
                m2_slope=m2.params[F],
                m3_slope=m3.params[F],
                difference=diff,
                reconstructed_difference=term,
            )
        )
    )
pd.concat(shifts).rename_axis("feature").to_csv(O / "reach_decomposition.csv")

show(
    "reach_decomposition",
    ["feature", "outcome", "reach_pct", "m2_slope", "m3_slope", "difference"],
)

# %% [markdown]
# ## 12 · Sensitivity to Unobserved Confounding

# Estimate robustness values and benchmark bounds in PySensemakr and verify the point-estimate calculations by projection. The primary intervals and tests retain HC3 inference.

# %%
"""Omitted-variable sensitivity on the M3 design, with independent projection checks."""

import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
import sensemakr

BENCHMARKS = ["log_budget", "log_lead"]
MULTIPLIERS = [1, 2, 3]


def residuals(y, x):
    """Projection using least squares, independent of the statsmodels t statistics."""
    a = x.to_numpy()
    return np.asarray(y) - a @ np.linalg.lstsq(a, y, rcond=None)[0]


def partial(y, x, covariate):
    full = residuals(y, x)
    reduced = residuals(y, x.drop(columns=covariate))
    return 1 - full.dot(full) / reduced.dot(reduced)


def check_projection(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=1e-10, rtol=0)


def sensitivity():
    d = pd.read_csv(O / "main_design.csv", index_col="imdb_id")
    design = d.drop(columns=Y + [PAIR])
    main = pd.read_csv(O / "figure_values.csv").set_index(["outcome", "feature"])
    summaries, benchmarks, curves = [], [], []
    for outcome, feature in [(Y[0], F[1]), (Y[1], F[2]), (Y[0], F[0]), (Y[0], F[3])]:
        key = dict(outcome=outcome, feature=feature)
        controls = design.drop(columns=feature)
        y, z = d[outcome], d[feature]
        # Classical OLS quantities recover the exact finite-sample geometry.
        # All primary tests and intervals remain in the HC3 results file.
        fit = sm.OLS(y, design).fit()
        assert fit.df_resid == 1000 and fit.nobs == 1037
        with warnings.catch_warnings(), np.errstate(divide="ignore"):
            # At alpha=1 the package evaluates 1/0 as infinity in an unused branch.
            warnings.filterwarnings(
                "ignore",
                message="Series.__getitem__ treating keys as positions",
                category=FutureWarning,
            )
            sense = sensemakr.Sensemakr(
                model=fit,
                treatment=feature,
                q=1,
                alpha=0.05,
                benchmark_covariates=BENCHMARKS,
                kd=MULTIPLIERS,
                ky=MULTIPLIERS,
                reduce=True,
            )
        stats = sense.sensitivity_stats
        u, v = residuals(z, controls), residuals(y, design)
        slope = u.dot(y) / u.dot(u)
        scale = np.linalg.norm(v) / np.linalg.norm(u)
        f = abs(slope) / scale
        rv = 2 * f / (np.sqrt(f**2 + 4) + f)
        check_projection(slope, main.loc[(outcome, feature), "beta"])
        check_projection(stats["estimate"], slope)
        check_projection(stats["se"] * np.sqrt(fit.df_resid), scale)
        check_projection(stats["rv_q"], rv)
        check_projection(stats["r2yd_x"], partial(y, design, feature))
        check_projection(scale * rv / np.sqrt(1 - rv), abs(slope))
        summaries.append(
            dict(
                **key,
                n=len(d),
                beta=slope,
                se_ols=stats["se"],
                df=int(fit.df_resid),
                partial_r2=stats["r2yd_x"],
                rv_zero=stats["rv_q"],
                rv_alpha05_classical_unadjusted=stats["rv_qa"],
                scale=scale,
                abs_rv_check_difference=abs(rv - stats["rv_q"])
            )
        )
        for r in sense.bounds.itertuples():
            mult, name = r.bound_label.split()
            k = int(mult.rstrip("x"))
            # Recreate benchmarking bounds from nested residual sums of squares.
            a = partial(z, controls, name)
            b = partial(y, design, name)
            r_d = k * a / (1 - a)
            c = k * a**2 / ((1 - k * a) * (1 - a))
            r_y = min(1, ((np.sqrt(k) + np.sqrt(c)) ** 2 / (1 - c)) * b / (1 - b))
            adjusted = slope - np.sign(slope) * scale * np.sqrt(r_d * r_y / (1 - r_d))
            check_projection([r.r2dz_x, r.r2yz_dx, r.adjusted_estimate], [r_d, r_y, adjusted])
            benchmarks.append(
                dict(
                    **key,
                    benchmark=name,
                    multiplier=k,
                    observed_x=a,
                    observed_y=b,
                    bound_x=r.r2dz_x,
                    bound_y=r.r2yz_dx,
                    adjusted_beta=r.adjusted_estimate,
                    adjusted_pct=100 * np.expm1(r.adjusted_estimate),
                    abs_beta_check_difference=abs(adjusted - r.adjusted_estimate)
                )
            )
        assert len(sense.bounds) == 6
        # Equal partial R-squared values range from 0 to 15 percent.
        for strength in np.linspace(0, 0.15, 301):
            new = slope - np.sign(slope) * scale * strength / np.sqrt(1 - strength)
            curves.append(
                dict(
                    **key,
                    strength=strength,
                    adjusted_beta=new,
                    adjusted_pct=100 * np.expm1(new)
                )
            )
    for values, file in [
        (summaries, "sensitivity_summary"),
        (benchmarks, "sensitivity_benchmarks"),
        (curves, "sensitivity_curve"),
    ]:
        pd.DataFrame(values).to_csv(O / (file + ".csv"), index=False)
    print(
        "PySensemakr verified by residual projections and 24 independent benchmark calculations."
    )


sensitivity()
show("sensitivity_summary")
show("sensitivity_benchmarks", ["outcome", "benchmark", "multiplier", "adjusted_pct"])

# %% [markdown]
# ## 13 · Figures E1–E6

# Each plot reads the newly calculated estimates and exports a PNG, PDF and SVG.

# %%
"""Journal figures from model tables. All labels use black ink."""

import os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.ticker import FuncFormatter
from matplotlib.colors import LinearSegmentedColormap
from scipy.stats import gaussian_kde

if os.getenv("TNR_FILE"):
    fm.fontManager.addfont(os.environ["TNR_FILE"])
font = fm.FontProperties(family=["Times New Roman", "Liberation Serif", "DejaVu Serif"])
family = fm.FontProperties(fname=fm.findfont(font)).get_name()
mpl.rcParams.update(
    {
        "font.family": family,
        "font.size": 16,
        "text.color": "black",
        "axes.labelcolor": "black",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.edgecolor": "#5B6670",
        "axes.linewidth": 0.8,
        "pdf.fonttype": 42,
        "svg.fonttype": "path",
        "axes.labelpad": 6,
        "xtick.major.size": 3,
        "ytick.major.size": 0,
        "ytick.major.pad": 9,
        "xtick.major.pad": 6,
        "savefig.facecolor": "white",
    }
)
wine, red, rose, blush, pale, ink, slate, sand, gold, cream = (
    "#713E50",
    "#800020",
    "#B97A8C",
    "#D9A7B3",
    "#EAD6D9",
    "#2B2B2B",
    "#5B6670",
    "#CFC7C2",
    "#E6C89A",
    "#F2E9D8",
)
colors = [red, slate]
pct = FuncFormatter(lambda x, _: ("%g" % x).replace("-", "−") + "%")


def number(x, precision=2):
    return f"{x:+.{precision}f}".replace("-", "−")


def band(ax, title):
    ax.add_patch(
        plt.Rectangle(
            (0, 1.03), 1, 0.153, transform=ax.transAxes, clip_on=False, fc="#F7F3EF", ec="none"
        )
    )
    ax.add_patch(
        plt.Rectangle(
            (0, 1.03), 0.016, 0.153, transform=ax.transAxes, clip_on=False, fc=red, ec="none"
        )
    )
    ax.text(
        0.045, 1.105, title, transform=ax.transAxes, va="center", fontsize=16.8, weight="bold"
    )


def save(fig, n, dest):
    for ext in ["png", "svg"]:
        fig.savefig(dest / f"Figure_E{n}.{ext}", dpi=330, bbox_inches="tight", pad_inches=0.065)
    plt.close(fig)


def grid(ax):
    ax.grid(axis="x", color="#E2DCD7", lw=0.8, zorder=0)
    ax.axvline(0, c=ink, lw=1.15, zorder=1)
    ax.xaxis.set_major_formatter(pct)
    ax.set_axisbelow(True)


def preview(name):
    if notebook:
        from IPython.display import display
        from PIL import Image

        with Image.open(O / name) as im:
            im.thumbnail((920, 640))
            display(im.copy())
    else:
        print(name)

# %% [markdown]
# ### Figure E1 · M3 estimates and HC3 intervals

# %%
def compare(dest):
    labels = ["Hotspot share", "Spatial compactness", "Face area gap", "Face contrast"]
    titles = ["A    Opening gross", "B    IMDb votes + 1"]
    table = pd.read_csv(O / "figure_values.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 3.95))
    fig.subplots_adjust(left=0.23, right=0.995, top=0.84, bottom=0.15, wspace=0.12)
    for j, ax in enumerate(axes):
        d = table[table.outcome == Y[j]].set_index("feature").loc[F]
        band(ax, titles[j])
        grid(ax)
        ax.set(xlim=(-18, 18), ylim=(-0.5, 3.5), xticks=[-15, -7.5, 0, 7.5, 15])
        ax.set_yticks([3, 2, 1, 0], labels if not j else [""] * 4)
        for i, r in enumerate(d.itertuples()):
            if r.holm_p < 0.10:
                ax.axhspan(3 - i - 0.43, 3 - i + 0.43, fc=cream, alpha=0.65, zorder=-2)
            ax.errorbar(
                r.beta_pct,
                3 - i,
                xerr=[[r.beta_pct - r.low_pct], [r.high_pct - r.beta_pct]],
                color=colors[j],
                lw=2.35,
                fmt=["o", "D"][j],
                capsize=4.2,
                capthick=1.6,
                ms=9,
                mfc=colors[j] if r.holm_p < 0.10 else "white",
                mew=1.9,
                zorder=4,
            )
    save(fig, 1, dest)


compare(O)
preview("Figure_E1.png")

# %% [markdown]
# ### Figure E2 · Opening gross across specifications

# %%
def sequence(dest):
    data = pd.read_csv(O / "main_models.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 3.8))
    fig.subplots_adjust(left=0.07, right=0.99, top=0.84, bottom=0.14, wspace=0.205)
    for j, ax in enumerate(axes):
        band(ax, (["A    Hotspot share", "B    Spatial compactness"])[j])
        d = data[(data.outcome == Y[0]) & (data.feature == F[j])].sort_values("step")
        ax.set(
            xlim=(0.58, 3.42),
            ylim=(-52, 52),
            xticks=[1, 2, 3],
            xticklabels=["M1", "M2", "M3"],
            yticks=[-40, -20, 0, 20, 40],
        )
        ax.yaxis.set_major_formatter(pct)
        ax.grid(axis="y", color="#E4DCD6", lw=0.8)
        ax.axhline(0, c=ink, lw=1.1)
        ax.plot(d.step, d.beta_pct, color=wine, lw=1.8)
        for r in d.itertuples():
            ax.errorbar(
                r.step,
                r.beta_pct,
                yerr=[[r.beta_pct - r.low_pct], [r.high_pct - r.beta_pct]],
                fmt="o",
                ms=9,
                color=red,
                mfc=red if r.step == 3 else "white",
                mew=1.7,
                capsize=5,
                lw=2.1,
            )
            ax.text(
                r.step,
                r.high_pct + 2.1 if r.high_pct < 34 else r.low_pct - 5.5,
                number(r.beta_pct) + "%",
                ha="center",
                va="bottom" if r.high_pct < 34 else "top",
                fontsize=15,
                bbox=dict(fc="white", ec="none", pad=0.15, alpha=0.90),
            )
    save(fig, 2, dest)


sequence(O)
preview("Figure_E2.png")

# %% [markdown]
# ### Figure E3 · Bootstrap distributions

# %%
def paired(dest):
    draws = pd.read_csv(O / "paired_draws.csv")
    detail = pd.read_csv(O / "paired_details.csv").set_index("feature")
    fig, ax = plt.subplots(figsize=(11.5, 3.38))
    fig.subplots_adjust(left=0.23, right=0.98, bottom=0.2, top=0.98)
    labels = ["Hotspot share", "Spatial compactness", "Face area gap", "Face contrast"]
    ax.set_yticks([3, 2, 1, 0], labels)
    ax.set(xticks=np.arange(-0.12, 0.13, 0.04), xlim=(-0.153, 0.143), ylim=(-0.34, 3.83))
    ax.axvline(0, c=ink, ls="--", lw=1.5)
    ax.grid(axis="x", color="#E4DCD6", lw=0.8)
    x = np.linspace(-0.15, 0.14, 600)
    for f, pos in zip(F, range(3, -1, -1)):
        r = detail.loc[f]
        y = gaussian_kde(draws[f])(x)
        y = pos + 0.68 * y / y.max()
        c = red if f == F[2] else slate
        ax.fill_between(x, pos, y, color=blush if f == F[2] else "#D3D7DA", alpha=0.84)
        ax.plot(x, y, color=c, lw=1.6)
        ax.plot([r.pointwise_low, r.pointwise_high], [pos, pos], lw=3, color=c)
        ax.plot(r.beta, pos, "o", color=c, ms=8)
    ax.set_xlabel("Standardized slope difference (opening gross minus votes)")
    save(fig, 3, dest)


paired(O)
preview("Figure_E3.png")

# %% [markdown]
# ### Figure E4 · Sample restrictions

# %%
def robustness(dest):
    df = pd.read_csv(O / "all_features.csv")
    sets = ["Main", WIDE, PRE, EXTRA]
    labels = ["Main sample", "600+ theaters", "Omit 2020–2021", "Include missing budgets"]
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 3.75))
    fig.subplots_adjust(left=0.25, right=0.99, top=0.82, bottom=0.14, wspace=0.11)
    for j, ax in enumerate(axes):
        band(ax, (["A    Compactness and gross", "B    Face gap and votes"])[j])
        grid(ax)
        ax.set(
            xlim=[(-16.5, 1.7), (-1.7, 16.5)][j],
            ylim=(-0.5, 3.5),
            xticks=[[-15, -10, -5, 0], [0, 5, 10, 15]][j],
        )
        ax.set_yticks([3, 2, 1, 0], labels if not j else [""] * 4)
        d = (
            df[(df.step == 3) & (df.outcome == Y[j]) & (df.feature == F[j + 1])]
            .set_index("sample")
            .loc[sets]
        )
        for i, r in enumerate(d.itertuples()):
            ax.errorbar(
                r.beta_pct,
                3 - i,
                xerr=[[r.beta_pct - r.low_pct], [r.high_pct - r.beta_pct]],
                color=colors[j],
                lw=2.25,
                fmt=["o", "D"][j],
                capsize=4,
                ms=8.7,
                mfc=colors[j] if r.holm_p < 0.10 else "white",
                mew=1.8,
            )
    save(fig, 4, dest)


robustness(O)
preview("Figure_E4.png")

# %% [markdown]
# ### Figure E5 · Partial regressions

# %%
def partial_plots(dest):
    d = pd.read_csv(O / "main_design.csv", index_col=0)
    all_x = d.drop(columns=Y + [PAIR])
    fig, axes = plt.subplots(1, 2, figsize=(11.55, 4.12))
    fig.subplots_adjust(left=0.08, right=0.985, top=0.83, bottom=0.23, wspace=0.23)
    raw = []
    for j, ax in enumerate(axes):
        feature = F[j + 1]
        controls = all_x.drop(columns=feature)
        a = residuals(d[feature], controls)
        b = residuals(d[Y[j]], controls)
        beta = a @ b / (a @ a)
        table = pd.read_csv(O / "sensitivity_summary.csv")
        np.testing.assert_allclose(beta, table.beta.iloc[j], atol=1e-10)
        raw.append(
            pd.DataFrame(
                dict(
                    imdb_id=d.index,
                    outcome=Y[j],
                    feature=feature,
                    x=a,
                    y=b,
                    partial_fit=a * beta,
                )
            )
        )
        band(ax, (["A    Residual log opening gross", "B    Residual log votes plus one"])[j])
        ax.scatter(a, b, c=colors[j], alpha=0.21, edgecolors="none", s=14, rasterized=True)
        ax.axhline(0, color=slate, lw=0.85, ls="--")
        ax.axvline(0, color=sand, lw=0.85)
        ax.plot([a.min(), a.max()], beta * np.array([a.min(), a.max()]), color=red, lw=2.4)
        ax.set_xlabel((["Residual compactness", "Residual face gap"])[j])
        ax.set_ylim(-4.3, 4.3)
        assert np.max(abs(b)) < 4.3, np.max(abs(b))
        ax.set_yticks([-4, -2, 0, 2, 4])
    pd.concat(raw).to_csv(O / "partial_residuals.csv", index=False)
    save(fig, 5, dest)


partial_plots(O)
preview("Figure_E5.png")

# %% [markdown]
# ### Figure E6 · Omitted-variable contours

# %%
def sensitivity_map(dest):
    df = pd.read_csv(O / "sensitivity_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.58))
    fig.subplots_adjust(left=0.093, right=0.90, top=0.82, bottom=0.22, wspace=0.19)
    cmap = LinearSegmentedColormap.from_list(
        "wine", [red, rose, pale, "#FFFCF9", cream, gold, "#B88952"]
    )
    ar = np.linspace(0, 0.15, 241)
    x, y = np.meshgrid(ar, ar)
    for j, ax in enumerate(axes):
        band(ax, (["A    Compactness and gross", "B    Face gap and votes"])[j])
        q = df.iloc[j]
        z = 100 * np.expm1(q.beta - np.sign(q.beta) * q.scale * np.sqrt(x * y / (1 - x)))
        im = ax.pcolormesh(
            x * 100, y * 100, z, cmap=cmap, vmin=-9, vmax=9, shading="auto", rasterized=True
        )
        ax.contour(
            x * 100,
            y * 100,
            z,
            levels=[-6, -3, 3, 6],
            colors=[wine],
            linewidths=0.8,
            alpha=0.55,
        )
        ax.contour(x * 100, y * 100, z, levels=[0], colors=ink, linewidths=2.1)
        ax.plot([0, 15], [0, 15], color=slate, lw=1.3, ls="--")
        rv = q.rv_zero * 100
        ax.plot(rv, rv, "o", ms=9, mew=1.6, mec="black", mfc="white")
        ax.text(
            rv - 1,
            rv - 1.05,
            f"{rv:.2f}%",
            ha="right",
            va="top",
            fontsize=16,
            weight="bold",
            bbox=dict(fc="white", ec="none", pad=1.5, alpha=0.90),
        )
        ax.set(xticks=[0, 5, 10, 15], yticks=[0, 5, 10, 15], xlim=(0, 15), ylim=(0, 15))
        ax.xaxis.set_major_formatter(pct)
        ax.yaxis.set_major_formatter(pct)
    fig.text(
        0.49,
        0.018,
        "Residual variation in the feature explained by the omitted factor",
        ha="center",
    )
    axes[0].set_ylabel("Outcome variation explained")
    cax = fig.add_axes([0.927, 0.22, 0.018, 0.60])
    cb = fig.colorbar(im, cax=cax, ticks=[-9, -6, -3, 0, 3, 6, 9], format=pct)
    cb.ax.tick_params(labelsize=14)
    save(fig, 6, dest)


sensitivity_map(O)
preview("Figure_E6.png")

# %% [markdown]
# ### Residual diagnostics

# %%
fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), layout="constrained")
inv = pd.read_csv(O / "influence.csv")
line = []
for j, ax in enumerate(axs):
    t = inv[inv.outcome == Y[j]].copy()
    ax.scatter(t.fitted, t.residual, s=10, color=colors[j], alpha=0.45, edgecolors="none")
    means = t.groupby(pd.qcut(t.fitted, 12), observed=True)[["fitted", "residual"]].mean()
    line.append(means.assign(outcome=Y[j]))
    ax.axhline(0, lw=1, c="black", ls="--")
    ax.plot(means.fitted, means.residual, "o-", c="black", ms=4, lw=1.1)
    ax.set(
        xlabel="Fitted log outcome",
        ylabel="Residual",
        title=["Opening gross", "IMDb votes + 1"][j],
    )
pd.concat(line).to_csv(O / "residual_bins.csv")
fig.savefig(O / "residuals.png", dpi=180)
plt.close(fig)

preview("residuals.png")

# %% [markdown]

# Control blocks and their empirical links with each outcome and each feature.
# Partial R2 compares residual sums of squares with and without a control block.
def block_links():
    data = pd.read_csv(O / "main_design.csv", index_col=0)
    controls = data.drop(columns=F + Y + [PAIR])
    blocks = {
        "Genre": controls.filter(regex="^genre_").columns.tolist(),
        "Year": controls.filter(regex="^year_").columns.tolist(),
        "Budget": ["log_budget"], "Minutes": ["runtime_minutes"],
        "Credits": ["log_lead"], "Theaters": ["log_theaters"]
    }
    def residual_ss(y, x):
        return sm.OLS(y, x).fit().ssr
    records = []
    for k in F + Y:
        design = controls.join(data[[f for f in F if f != k]])
        full = residual_ss(data[k], design)
        for name, cols in blocks.items():
            reduced = residual_ss(data[k], design.drop(columns=cols))
            records.append([name, k, 100*(1-full/reduced)])
    pd.DataFrame(records,columns=["block","target","partial_r2_pct"]).to_csv(O / "links.csv",index=False)

block_links()
# Joint hypotheses and profile contrasts, accounting for covariance among slopes.
design = pd.read_csv(O / "main_design.csv", index_col=0)
x = design.drop(columns=Y+[PAIR])
joint_rows, contrasts = [], []
for outcome in Y+[PAIR]:
    model = sm.OLS(design[outcome], x).fit(cov_type="HC3", use_t=True)
    restriction = np.eye(len(x.columns))[x.columns.get_indexer(F)]
    for group, rows in [("All",restriction),("Detail",restriction[:2]),("Face",restriction[2:])]:
        test = model.f_test(rows)
        joint_rows.append([outcome,group,float(test.fvalue),test.df_num,test.df_denom,float(test.pvalue)])
    if outcome in Y:
        for label, vector in [("H and C both +1 SD",restriction[0]+restriction[1]),("H +1 SD and C -1 SD",restriction[0]-restriction[1])]:
            test = model.t_test(vector)
            values = np.r_[test.effect,test.conf_int().ravel()]
            contrasts.append([outcome,label,*list(100*np.expm1(values)),float(test.pvalue)])
pd.DataFrame(joint_rows,columns=["outcome","block","F","df1","df2","p"]).to_csv(O/"joint.csv",index=False)
pd.DataFrame(contrasts,columns=["outcome","profile","pct","low","high","raw_p"]).to_csv(O/"profiles.csv",index=False)
allf["raw_stars"] = allf.p.map(stars)
allf["holm_stars"] = allf.holm_p.map(stars)
allf.to_csv(O/"estimates.csv",index=False)
print("Completed all specifications.")

# Confirm that the inputs support the two illustrative combinations.
# A one-SD distance between profiles corresponds to -0.5 to +0.5 on each axis.
near = []
for h in [-.5,.5]:
    for c in [-.5,.5]:
        selected = design[F[0]].sub(h).abs().le(.25) & design[F[1]].sub(c).abs().le(.25)
        near.append([h,c,selected.sum()])
pd.DataFrame(near,columns=["H_z","C_z","films_within_quarter_sd"]).to_csv(O/"support.csv",index=False)
