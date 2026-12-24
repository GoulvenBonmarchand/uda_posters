# Human ratings

Run `python validation/draw_validation.py` from the repository root in the notebook environment. It selects 20 calibration and 160 holdout posters and only creates missing sheets.

The three supplied sheets are blank. Each coder must score both holdout columns with integers from 1 to 5 before `python validation/validate_annotations.py` can compute agreement and save validation/results/. Keep IDs and file names intact.

The separate 50-poster follow-up summarized in [validation_context.csv](../statistical_analysis/validation_context.csv) is the evidence used by the report.
