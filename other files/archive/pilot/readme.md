> Historical snapshot. For current paths and outputs see the [project README](../../../README.md).

# Poster Design and Opening-Weekend Box Office

These three notebooks prepare film data, extract visual features from 1,523 movie posters and study their associations with opening-weekend gross and IMDb vote counts.

## How to run

Use Python with Jupyter, pandas, NumPy, Matplotlib, Pillow, OpenCV and statsmodels. Keep `Data/` in place. Open the notebooks from the project root and run all cells in order.

1. [Data quality check](../../../01_data_quality_check.ipynb) checks film IDs, missing values and poster availability, then corrects a budget error. It saves the full cleaned sample to `Data/film_sample_final.csv` and films with a reported budget to `Data/film_clean_reduce.csv`.
2. [Feature creation](../../../02_features_creation.ipynb) uses both cleaned files and the images in `Data/posters/`. It computes detail hotspot share, spatial compactness, dominant-face area gap and face-to-surround detail contrast. It checks the results against `Data/poster_features.csv` and saves the combined data to `Data/film_sample_features.csv`.

3. [Statistical analysis](../../../03_statistical_analysis.ipynb) reads `Data/film_sample_features.csv`, fits linear models for both outcomes and checks how the results change across samples and after the budget correction. It saves the new tables in `Data/results/notebook_analysis/` and preserves the pilot results.

## Analysis sample

The final CSV keeps all 1,523 films. Filter on `in_common_models == True` to select the 1,037 films used for both outcomes.

The YuNet model license is in [YuNet_LICENSE.txt](../../../Data/models/YuNet_LICENSE.txt).
