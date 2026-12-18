> Historical snapshot. For current paths and outputs see the [project README](../../../README.md).

# Inventaire temporaire des fichiers préexistants

Les résultats à examiner en priorité sont les **mesures visuelles**, les **régressions** et leur **interprétation dans le README de Data**. Ces fichiers étaient déjà présents avant la création des notebooks de calcul et d’analyse. Leurs résultats concordent avec l’étude pilote décrite dans le PDF. Les fichiers locaux ne permettent pas d’identifier leur auteur.

La [version 1089 du jeu de données Kaggle](https://www.kaggle.com/datasets/alanvourch/tmdb-movies-daily-updates/versions/1089) contient uniquement `TMDB_all_movies.csv` et `etl_state.json`. Le projet utilise aussi Lock5Data, IMDb et les images de TMDB. Les tableaux ci-dessous distinguent les résultats calculés, les fichiers de préparation et les sources.

## 1. Résultats déjà présents

| Fichier | Contenu et origine probable |
|---|---|
| [poster_features.csv](Data/poster_features.csv) | 12 mesures visuelles pour 1 523 affiches, dont les quatre du projet. Le script `extract_features.py` produit ce fichier. Le deuxième notebook recalcule les mesures depuis les images et compare ses résultats à ce CSV. |
| [analysis_dataset.csv](Data/results/analysis_dataset.csv) | Table de 1 523 films réunissant métadonnées, mesures et critères de sélection. Elle conserve l’ancien budget de 5 USD pour le documentaire des Beatles, corrigé à 5 millions dans les notebooks. |
| [regression_results.csv](Data/results/regression_results.csv) | 66 lignes de résultats du pilote, dont les coefficients, intervalles de confiance, p-values et tests de robustesse. L’ancien budget explique les écarts avec les nouvelles régressions. |
| [feature_spearman.csv](Data/results/feature_spearman.csv) | Matrice des corrélations de Spearman entre les quatre mesures visuelles sur l’échantillon principal. |
| [coverage_by_year.csv](Data/results/coverage_by_year.csv) | Effectifs par année de 2012 à 2023, des enregistrements initiaux aux films retenus dans les modèles. |
| [Data/README.md](Data/README.md) | Présente déjà les estimations du pilote, leur interprétation, le protocole d’annotation et les commandes pour reproduire l’analyse. À distinguer du [README des notebooks](readme.md). |

Le script `analyze_outcomes.py` écrit les quatre CSV de cette section situés dans `other files/archive/pilot/Data/results/`. Le relancer peut remplacer les résultats préexistants.

## 2. Sélection des films et contrôles préexistants

| Fichier | Rôle |
|---|---|
| [title_match_audit.csv](../../../Data/audits/title_match_audit.csv) | Suit le rapprochement des 2 139 entrées de box-office avec les films TMDB et IMDb, y compris les exclusions. |
| [linked_films.csv](../../../Data/prepared/linked_films.csv) | Liste les 1 597 films identifiés et admissibles avant vérification des affiches. |
| [poster_retrieval.csv](../../../Data/audits/poster_retrieval.csv) | Consigne les URL, le statut de récupération, les dimensions et les empreintes des images pour les 1 597 films. |
| [film_sample.csv](../../../Data/prepared/film_sample.csv) | Réunit les 1 523 films avec une affiche exploitable. Ce fichier déjà préparé sert de point de départ au premier notebook. |
| [box_office_spot_checks.csv](Data/results/box_office_spot_checks.csv) | Compare les recettes et le nombre de salles de 29 films aux chiffres de Box Office Mojo. |
| [poster_visual_spot_checks.csv](Data/results/poster_visual_spot_checks.csv) | Consigne le contrôle de correspondance entre l’affiche et le titre pour 24 films. |
| [window_exclusions.csv](../../../Data/sources/window_exclusions.csv) | Documente l’exclusion de *Tenet* pour une période d’ouverture atypique. Le deuxième notebook utilise cette décision pour définir l’échantillon comparable. |

Aucun des sept scripts présents ne crée les trois derniers fichiers. Leur méthode de création reste à confirmer.

## 3. Fiches d’annotation

Les trois fiches contiennent chacune les mêmes 20 affiches de calibration et 160 affiches à évaluer. Les deux colonnes de notes sont vides dans chaque fichier. **Aucun résultat de validation humaine n’est disponible dans ces fiches.**

| Fichier | Rôle |
|---|---|
| [annotation_coder_1.csv](../../validation/annotation_coder_1.csv) | Grille du premier évaluateur pour noter la concentration des détails et la dominance du visage de 1 à 5. |
| [annotation_coder_2.csv](../../validation/annotation_coder_2.csv) | Grille indépendante du deuxième évaluateur sur les mêmes affiches. |
| [annotation_coder_3.csv](../../validation/annotation_coder_3.csv) | Grille du troisième évaluateur, utilisée avec les deux autres pour mesurer l’accord et calculer les notes médianes. |

## 4. Les sept scripts Python

| Script | Ce qu’il fait |
|---|---|
| [link_films.py](../../../scripts/link_films.py) | Rapproche les fichiers Lock5Data, TMDB et IMDb par titre, année et identifiants. Écrit `title_match_audit.csv` et `linked_films.csv`. |
| [download_posters.py](../../../scripts/download_posters.py) | Récupère les affiches ou utilise les images locales, vérifie leur intégrité et repère les doublons. Écrit `poster_retrieval.csv` et `film_sample.csv`. |
| [extract_features.py](Data/extract_features.py) | Analyse les images avec OpenCV et YuNet. Calcule les mesures de détail, de visage, de luminosité et de saturation dans `poster_features.csv`. |
| [analyze_outcomes.py](Data/analyze_outcomes.py) | Utilise `film_sample.csv` et `poster_features.csv` pour ajuster les régressions du pilote, comparer les deux résultats et tester leur robustesse. Il ne lit pas les données corrigées des notebooks. |
| [draw_validation.py](../../validation/draw_validation.py) | Sélectionne les 180 affiches en équilibrant les années et crée les grilles d’annotation absentes. Préserve les grilles existantes. |
| [validate_annotations.py](../../validation/validate_annotations.py) | Vérifie les notes, mesure l’accord entre évaluateurs avec le kappa pondéré, compare les notes humaines aux mesures automatiques et repère les désaccords. Les notes manquantes empêchent son exécution complète. |
| [verify_analysis.py](Data/verify_analysis.py) | Contrôle les images, les identifiants, les effectifs et les vérifications de box-office. Recalcule les estimations principales et leurs incertitudes pour contrôler les résultats du pilote. |

## 5. Sources et fichiers techniques

| Fichier ou dossier | Rôle |
|---|---|
| [source_manifest.csv](../../../Data/sources/source_manifest.csv) | Recense les cinq sources de données, leurs versions, leurs URL et leurs empreintes. L’archive TMDB et les deux fichiers IMDb référencés sont absents du dossier local. |
| [HollywoodMovies2018.csv](../../../Data/sources/HollywoodMovies2018.csv) | Première table de box-office issue de Lock5Data, avec 1 295 lignes. |
| [HollywoodMovies2019_2023.csv](../../../Data/sources/HollywoodMovies2019_2023.csv) | Deuxième table de box-office issue de Lock5Data, avec 844 lignes. |
| [Lock5Data_GPL-2.txt](../../../Data/sources/Lock5Data_GPL-2.txt) | Licence de Lock5Data. |
| [posters/](../../../Data/posters/) | Les 1 523 images utilisées pour recalculer les mesures visuelles. |
| [face_detection_yunet_2023mar.onnx](../../../Data/models/face_detection_yunet_2023mar.onnx) | Modèle préentraîné de détection des visages utilisé par le deuxième notebook. |
| [YuNet_LICENSE.txt](../../../Data/models/YuNet_LICENSE.txt) | Licence du modèle YuNet. |
| [requirements.txt](Data/requirements.txt) | Versions des bibliothèques Python prévues pour les scripts existants. |

## 6. Repères pour distinguer les nouvelles sorties

| Notebook | Fichiers produits |
|---|---|
| [01_data_quality_check.ipynb](../../../01_data_quality_check.ipynb) | `Data/film_sample_final.csv` contient les données corrigées. `Data/film_clean_reduce.csv` conserve les 1 276 films avec budget renseigné. |
| [02_features_creation.ipynb](../../../02_features_creation.ipynb) | `Data/film_sample_features.csv` regroupe les données corrigées, les mesures recalculées et les indicateurs de sélection. |
| [03_statistical_analysis.ipynb](../../../03_statistical_analysis.ipynb) | [Data/results/notebook_analysis/](../../../Data/results/) contient les modèles principaux (`main_models.csv`), la comparaison des deux résultats (`paired_comparison.csv`), les tests de robustesse (`robustness_checks.csv`) et les corrélations (`spearman_correlations.csv`). |

**À clarifier avec l’équipe** — Qui a préparé le dossier du pilote et les trois fichiers de contrôle sans script de création identifié ? Conserver les fichiers en attendant, car plusieurs servent encore d’entrées aux deux premiers notebooks.