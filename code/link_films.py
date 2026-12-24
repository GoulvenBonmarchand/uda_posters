"""Link the released Lock5Data opening tables to TMDB movies and official IMDb votes."""
import argparse
import unicodedata
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "Data"
PREPARED = ROOT / "prepared"
AUDITS = ROOT / "audits"
YEARS = range(2012, 2024)
COLS = [
    "id", "title", "original_title", "release_date", "imdb_id", "original_language",
    "runtime", "budget", "genres", "poster_path", "status", "cast",
]


def normalize(value):
    text = unicodedata.normalize("NFKD", str(value).casefold()).replace("&", "and")
    return "".join(char for char in text if char.isalnum())


def openings(directory):
    first = pd.read_csv(directory / "HollywoodMovies2018.csv").rename(columns={
        "LeadStudio": "distributor", "TheatersOpenWeek": "opening_theaters",
        "OpeningWeekend": "gross_millions", "DomesticGross": "domestic_millions",
        "Budget": "archive_budget_millions", "BOAvgOpenWeekend": "published_per_theater",
    })
    second = pd.read_csv(directory / "HollywoodMovies2019_2023.csv").rename(columns={
        "Distributor": "distributor", "TheatersOpen": "opening_theaters",
        "OpenBO": "gross_millions", "DomesticBO": "domestic_millions",
        "Budget": "archive_budget_millions", "BOAvgOpen": "published_per_theater",
    })
    first["archive"] = "HollywoodMovies2018"
    second["archive"] = "HollywoodMovies2019_2023"
    table = pd.concat([first, second], ignore_index=True).rename(columns={
        "Movie": "archive_title", "Year": "release_year",
    })
    cols = ["archive", "archive_title", "release_year", "distributor", "opening_theaters",
            "gross_millions", "domestic_millions", "archive_budget_millions", "published_per_theater"]
    table = table[cols].copy()
    table["opening_row_id"] = table.index + 1
    table["title_key"] = table.archive_title.map(normalize)
    table["opening_gross_usd"] = (table.gross_millions * 1e6).round().astype("Int64")
    table["source_status"] = "eligible_opening"
    duplicate = table.duplicated(["title_key", "release_year"], keep=False)
    bad = (
        ~table.opening_gross_usd.gt(0).fillna(False)
        | ~table.opening_theaters.gt(0) | ~table.opening_theaters.mod(1).eq(0)
        | table.gross_millions.gt(table.domestic_millions + .015)
    )
    table.loc[bad, "source_status"] = "invalid_opening_pair"
    table.loc[duplicate, "source_status"] = "ambiguous_archive_title_year"
    return table


def metadata(path):
    blocks = []
    with ZipFile(path) as zf, zf.open("TMDB_all_movies.csv") as source:
        for block in pd.read_csv(source, usecols=COLS, chunksize=100_000, low_memory=False):
            block["release_year"] = pd.to_numeric(block.release_date.str[:4], errors="coerce")
            block = block.loc[block.release_year.between(2007, 2023) & block.status.eq("Released")].copy()
            block["release_year"] = block.release_year.astype(int)
            block["lead_cast_name"] = block.cast.str.split(", ", n=1).str[0].str.strip()
            blocks.append(block.drop(columns="cast"))
    return pd.concat(blocks, ignore_index=True)


def match_openings(source, films):
    movie_keys = pd.concat([
        films[["id", "release_year", title]].rename(columns={title: "key_title"})
        for title in ("title", "original_title")
    ]).dropna(subset="key_title")
    movie_keys["title_key"] = movie_keys.key_title.map(normalize)
    cols = ["title_key", "release_year"]
    movie_keys = movie_keys[["id", *cols]].drop_duplicates()
    links = source.loc[source.source_status.eq("eligible_opening")].merge(movie_keys, on=cols)
    ambiguity = links.duplicated("opening_row_id", keep=False)
    return links.loc[~ambiguity].merge(films, on=["id", "release_year"], validate="many_to_one"), links.loc[
        ambiguity, "opening_row_id"
    ].unique()


def credits(films, matched):
    people = pd.DataFrame({
        "person_key": matched.lead_cast_name.fillna("").map(normalize),
        "opening_row_id": matched.opening_row_id,
        "study_year": matched.release_year,
    })
    history = films.loc[
        films.runtime.ge(60) & films.lead_cast_name.notna(),
        ["id", "release_year", "lead_cast_name"],
    ].copy()
    history["person_key"] = history.lead_cast_name.map(normalize)
    options = people.loc[people.person_key.ne("")].merge(history, on="person_key")
    prior = options.loc[(options.study_year - options.release_year).between(1, 5)]
    counts = prior.groupby("opening_row_id").id.nunique()
    return matched.opening_row_id.map(counts).fillna(0).where(people.person_key.ne("")).astype("Int64")


def read_imdb_lookup(source, imdb_ids):
    blocks = []
    cols = ["tconst", "titleType", "primaryTitle", "originalTitle", "isAdult", "startYear", "runtimeMinutes"]
    for block in pd.read_csv(source, sep="\t", usecols=cols, dtype=str, na_values="\\N",
                             chunksize=150_000):
        blocks.append(block.loc[block.tconst.isin(imdb_ids)])
    return pd.concat(blocks, ignore_index=True)


def ordered_quality(candidates):
    reasons = pd.Series("metadata_eligible", index=candidates.index)
    rules = [
        (candidates.imdb_id.duplicated(keep=False) | candidates.id.duplicated(keep=False),
         "duplicate_title_id_across_opening_records"),
        (~candidates.imdb_id.fillna("").str.fullmatch(r"tt\d{7,}"), "missing_imdb_id"),
        (~candidates.titleType.eq("movie") | ~candidates.isAdult.eq("0"), "imdb_not_nonadult_movie"),
        (~candidates.imdb_year_difference.le(1), "inconsistent_imdb_release_year"),
        (~candidates.imdb_title_corresponds, "inconsistent_imdb_title"),
        (~candidates.original_language.eq("en"), "not_english_original_language"),
        (candidates.genres.fillna("").str.contains(r"(?:^|, )Animation(?:, |$)"), "animation"),
        (candidates.genres.fillna("").eq("") | ~candidates.runtime.ge(60), "missing_genre_or_short_runtime"),
        (~candidates.poster_path.fillna("").str.fullmatch(r"/[A-Za-z0-9_-]+\.(?:jpg|png|jpeg|webp)"),
         "missing_valid_poster_path"),
        (~candidates.imdb_num_votes.gt(0).fillna(False), "missing_official_imdb_votes"),
    ]
    for mask, label in rules:
        reasons.loc[reasons.eq("metadata_eligible") & mask] = label
    return reasons


def build(args):
    source = openings(args.directory)
    films = metadata(args.directory / "tmdb_cast.zip")
    matched, ambiguity = match_openings(source, films)
    imdb_ids = set(matched.imdb_id.dropna())
    info = read_imdb_lookup(args.directory / "title.basics.tsv.gz", imdb_ids)
    # Some empty IMDb IDs occur in multiple metadata records and are excluded before the join.
    matched = matched.merge(info, left_on="imdb_id", right_on="tconst", how="left", validate="many_to_one")
    matched["imdb_year_difference"] = (pd.to_numeric(matched.startYear, errors="coerce")
                                        - matched.release_year).abs()
    a = matched[["archive_title", "title", "original_title"]].fillna("").map(normalize)
    b = matched[["primaryTitle", "originalTitle"]].fillna("").map(normalize)
    matched["imdb_title_corresponds"] = np.logical_or.reduce([
        a[col1].eq(b[col2]) & a[col1].ne("")
        for col1 in a for col2 in b
    ])
    ratings = pd.read_csv(args.ratings, sep="\t", usecols=["tconst", "numVotes"])
    ratings = ratings.loc[ratings.tconst.isin(imdb_ids)].rename(columns={
        "tconst": "imdb_id", "numVotes": "imdb_num_votes",
    })
    matched = matched.merge(ratings, on="imdb_id", how="left", validate="many_to_one")
    matched["prior_lead_credits"] = credits(films, matched)
    matched["match_status"] = ordered_quality(matched)
    matched["budget_usd"] = matched.budget.where(matched.budget.gt(0))
    matched["budget_source"] = "TMDB"
    substitute = matched.budget_usd.isna() & matched.archive_budget_millions.gt(0)
    matched.loc[substitute, "budget_usd"] = matched.loc[substitute, "archive_budget_millions"] * 1e6
    matched.loc[substitute, "budget_source"] = "Lock5Data"
    matched.loc[matched.budget_usd.isna(), "budget_source"] = "missing"
    matched = matched.rename(columns={"id": "tmdb_id", "runtime": "runtime_minutes",
                                      "primaryTitle": "imdb_primary_title", "startYear": "imdb_start_year"})
    matched["poster_url"] = "https://image.tmdb.org/t/p/w342" + matched.poster_path
    matched["poster_file"] = "posters/" + matched.imdb_id + ".jpg"
    keep = [
        "opening_row_id", "archive", "archive_title", "title", "release_year", "imdb_id", "tmdb_id",
        "imdb_primary_title", "imdb_start_year", "imdb_num_votes", "original_language", "genres",
        "runtime_minutes", "budget_usd", "budget_source", "lead_cast_name", "prior_lead_credits",
        "distributor", "opening_gross_usd", "opening_theaters", "domestic_millions",
        "poster_path", "poster_url", "poster_file", "match_status",
    ]
    elig = matched.loc[matched.match_status.eq("metadata_eligible"), keep].sort_values("imdb_id")
    audit_cols = ["opening_row_id", "tmdb_id", "imdb_id", "title", "imdb_primary_title",
                  "imdb_start_year", "match_status"]
    audit = source.rename(columns={"source_status": "archive_status"}).merge(
        matched[audit_cols], on="opening_row_id", how="left", validate="one_to_one"
    )
    audit.loc[audit.opening_row_id.isin(ambiguity), "match_status"] = "ambiguous_tmdb_title_year"
    audit["match_status"] = audit.match_status.fillna(audit.archive_status.replace({
        "eligible_opening": "unmatched_title_year",
    }))
    PREPARED.mkdir(parents=True, exist_ok=True)
    AUDITS.mkdir(parents=True, exist_ok=True)
    audit.to_csv(AUDITS / "title_match_audit.csv", index=False)
    elig.to_csv(PREPARED / "linked_films.csv", index=False)
    print(audit.match_status.value_counts().to_string(), flush=True)
    print(elig.groupby("release_year").size().to_string(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--ratings", type=Path, required=True)
    build(parser.parse_args())
