# Movie posters, opening-weekend revenue and IMDb votes

Team 6 measured four visual features on 1,523 posters for films released from 2012 through 2023. The final models compare 1,037 films with complete data.

**Start with the [eight estimates](statistical_analysis/results/presentation_table.csv)** or browse the [results guide](statistical_analysis/results/README.md). Two associations remain significant at 5% after Holm adjustment.

| One standard deviation higher | Adjusted difference | 95% confidence interval | Holm p |
|---|---:|---:|---:|
| Spatial compactness of detail | −8.56% in opening gross | −14.20% to −2.55% | 0.0235 |
| Area gap between the two largest faces | +8.37% in IMDb votes plus one | +1.98% to +15.16% | 0.0383 |

These are observational associations. Vote count measures participation and says nothing about whether viewers liked the film.

## Follow the study

| Stage | Where to look |
|---|---|
| Collection | [scripts](scripts/) links records and retrieves posters. [Data](Data/README.md) contains the frozen sample. |
| Cleaning | [01_data_quality_check.ipynb](01_data_quality_check.ipynb) checks records and corrects one budget. |
| Measurement | [02_features_creation.ipynb](02_features_creation.ipynb) computes the visual features. |
| Human ratings | [validation](validation/README.md) contains the sampling procedure and blank scoring sheets. |
| Regression | [statistical_analysis](statistical_analysis/README.md) reproduces the models, figures and checks. |
| Reports | [deliverables](deliverables/README.md) receives the English and Chinese reports. |
| Background | [Project documents](docs/README.md) and [earlier analyses](archive/README.md) explain the study history. |

## Reproduce the results

Use the [analysis instructions](statistical_analysis/README.md) with Python 3.12. The recorded data are included. Neither a new download nor a notebook run is required.

To explore the upstream workflow, install the root requirements in a separate environment and start JupyterLab from this directory. Run notebooks 01 and 02 in order on a working copy. They write to Data/processed and can change the bytes checked by the analysis. Keep the original data for exact replication.

    python -m pip install -r requirements.txt
    python -m jupyter lab
