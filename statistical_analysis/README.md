# Team 6 | Movie posters and opening-weekend revenue

## Reproduce from the repository root

Use a separate analysis environment. Run `cd statistical_analysis` first. The commands below assume this working directory. To review existing outputs, open the [results guide](results/README.md).

prepare_inputs.py copies the listed files from ../Data and ../archive into the local inputs folder, normalizing text line endings to LF and checking the original SHA-256 manifests. Only validation_ids.csv is tracked there. It reproduces the first three columns of image_audit/validation_key.csv and matches the original hash. Generated copies are ignored by Git. A mismatch means the source differs from the frozen sample.

Run on a clean copy to preserve tracked outputs. Report.py writes both Word reports into [deliverables](../deliverables/).

Use 64-bit Python 3.12 in a fresh virtual environment. Keep pandas 2.2.3 for this step. With pandas 3.1.1 from the notebook environment, PySensemakr 0.0.8 raises KeyError during sensitivity analysis. All film and image inputs are included. The Python interpreter must run with assertions enabled. Paths are relative to each script.

### Replicate from the film and feature handoff

    python -m pip install -r requirements.txt
    python prepare_inputs.py
    python E_Analysis.py
    python Report.py
    python Verify.py

### Replicate from the handoff and independently remeasure all 1,523 posters

    python -m pip install -r requirements-posters.txt
    python prepare_inputs.py --posters
    python E_Analysis.py --posters
    python Report.py
    python Verify.py

Use either sequence. The second also checks file digests, archive row linkage, 29 opening checks, poster measurements and the effect of numerical precision. The default estimates use the delivered feature precision after comparison. OpenCV and image decoder versions affect low-order decimals. Use the pinned environment. The Python files in code are called by the image audit. The shared matching functions in ../scripts/link_films.py show how B formed links. The input boundary is the delivered film match, not a new download of external database snapshots. For Times New Roman chart labels, set TNR_FILE to an installed .ttf file before running. The chart fallback is Liberation Serif.

## Inputs and analysis

* inputs/film_sample.csv and film_sample_final.csv document the single production budget correction for tt2531318. The film omission check keeps the original genre set. The archived $5 budget is evaluated only as an audit.
* inputs/film_sample_features.csv contains raw image measurements. inputs/source_manifest.csv identifies the upstream archives. inputs/reference holds older team checks. inputs/validation_ids.csv is a legacy sampling list used in the extraction audit.
* results/main_sample.csv contains one row per IMDb ID. The four feature columns are z scores on 1,037 films. results/comparable_films.csv preserves original units for 1,522 comparable openings. main_design.csv holds the predictors and both logged outcomes plus the standardized paired contrast. age_link.csv records all 288 later films and their rating availability.
* Gross is the archived North American opening in dollars. Votes count IMDb title votes at the recorded snapshot. Revenue and votes plus one enter as natural logs. Categorical genres are multi-label. Log opening theaters measure distribution breadth. Distributor controls use the delivered label strings and pool labels with fewer than ten observations. A rating check compares PG, PG-13 and R in 276 films with PG-13 as reference.
* The two human validation correlations and face benchmark on page 7 come from the supplied D follow-up summary (Jessica and Rita, 50 posters). See validation_context.csv. These external summaries inform interpretation. All regressions and model selection rules use film records and image measures. The independent D ratings remain with the validation team.
* Report.py creates the bilingual Word files and English tables E1–E7. Its prose is specific to this frozen sample. Inspect the written interpretation before using the scripts with a different dataset.

## Outputs

* estimates.csv gives full-precision slopes, HC3 uncertainty and raw and Holm significance. Table_E3.csv is the main comparison. Table_E4.csv also adjusts each earlier column across its four features. The asterisks indicate p < .10, .05 and .01. For percentage contrasts use 100 times exp(beta) minus 100. Paired estimates are in SD units. Joint tests and exploratory profile contrasts have individual p values.
* fit.csv, joint.csv, increment.csv, all_terms.csv, links.csv and profiles.csv document fit, feature blocks, comparison with control-only models, complete regressions, partial R squared and joint changes. support.csv counts observations within 0.25 SD of illustrative H and C coordinates.
* model_membership.csv tracks each model. For the 1,233-film specification the single missing lead record gets its own indicator. Its leverage is one. The code projects it out for HC3 and checks the remaining coefficients against the full regression.
* paired_draws.csv contains 5,000 paired film resamples (seed 20261217). paired_details.csv, deletion_bounds.csv, influence.csv, feature_vif.csv and reach_decomposition.csv cover paired inference and diagnostics. sensitivity_summary.csv, sensitivity_benchmarks.csv and sensitivity_curve.csv contain the PySensemakr results. Robustness values for zero refer to point estimates.
* Results include six figures (PNG and SVG) and residuals.png. Logs document the two execution paths. verification.csv compares the regressions with independent QR calculations. Verify.py independently checks the main equations, tables and joint tests.
