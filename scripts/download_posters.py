"""Download the linked poster files and record exact hashes and image checks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import hashlib
from io import BytesIO
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "Data"
PREPARED = ROOT / "prepared"
AUDITS = ROOT / "audits"
MAX_BYTES = 5_000_000
POSTER_PREFIX = "https://image.tmdb.org/t/p/w342/"


def inspect(payload):
    with Image.open(BytesIO(payload)) as image:
        image.load()
        width, height = image.size
        if width < 200 or height < 280 or not .55 <= width / height <= .80:
            return {"poster_status": "outside_portrait_dimensions", "width": width, "height": height}
        return {
            "poster_status": "usable", "width": width, "height": height,
            "poster_sha256": hashlib.sha256(payload).hexdigest(),
            "pixel_sha256": hashlib.sha256(image.convert("RGB").tobytes()).hexdigest(),
        }


def retrieve(row, cache, local_only):
    record = {"imdb_id": row.imdb_id, "poster_url": row.poster_url}
    path = ROOT / row.poster_file
    assert path == ROOT / "posters" / f"{row.imdb_id}.jpg"
    assert row.poster_url.startswith(POSTER_PREFIX)
    if path.is_file():
        try:
            return {**record, **inspect(path.read_bytes())}
        except (OSError, ValueError):
            pass
    if cache is not None:
        cached = cache / path.name
        if cached.is_file():
            payload = cached.read_bytes()
            try:
                checked = inspect(payload)
            except (OSError, ValueError):
                checked = {}
            if checked:
                if checked["poster_status"] == "usable":
                    temporary = path.with_suffix(".partial")
                    temporary.write_bytes(payload)
                    temporary.replace(path)
                return {**record, **checked}
    if local_only:
        return {**record, "poster_status": "not_available_in_download_pass"}
    for attempt in range(3):
        try:
            query = Request(row.poster_url, headers={"User-Agent": "Team6-Research-Poster-Analysis/1.0"})
            with urlopen(query, timeout=15) as response:
                if not response.headers.get_content_type().startswith("image/"):
                    return {**record, "poster_status": "non_image_response"}
                payload = response.read(MAX_BYTES + 1)
        except HTTPError as error:
            if error.code in (403, 404, 410):
                return {**record, "poster_status": f"http_{error.code}"}
            if attempt == 2:
                return {**record, "poster_status": f"http_{error.code}"}
            time.sleep(2 ** (attempt + 1))
            continue
        except (URLError, TimeoutError, OSError):
            if attempt == 2:
                return {**record, "poster_status": "download_error"}
            time.sleep(2 ** (attempt + 1))
            continue
        if len(payload) > MAX_BYTES:
            return {**record, "poster_status": "oversize_image"}
        try:
            checked = inspect(payload)
        except (OSError, ValueError):
            return {**record, "poster_status": "undecodable_image"}
        if checked["poster_status"] == "usable":
            temporary = path.with_suffix(".partial")
            temporary.write_bytes(payload)
            temporary.replace(path)
        return {**record, **checked}
    raise RuntimeError(f"Unexpected download state for {row.imdb_id}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional directory of poster bytes downloaded from the listed URLs")
    parser.add_argument("--local-only", action="store_true", help="Use only the supplied cache and existing images")
    args = parser.parse_args()
    (ROOT / "posters").mkdir(exist_ok=True)
    PREPARED.mkdir(parents=True, exist_ok=True)
    AUDITS.mkdir(parents=True, exist_ok=True)
    films = pd.read_csv(PREPARED / "linked_films.csv")
    assert films.imdb_id.is_unique and films.tmdb_id.is_unique
    entries = []
    with ThreadPoolExecutor(max_workers=12) as workers:
        for index, record in enumerate(workers.map(partial(retrieve, cache=args.cache, local_only=args.local_only), films.itertuples(index=False)), 1):
            entries.append(record)
            if index % 200 == 0:
                print(f"Checked {index}/{len(films)} poster URLs", flush=True)
    audit = pd.DataFrame(entries)
    repeated = audit.pixel_sha256.notna() & audit.pixel_sha256.duplicated(keep=False)
    audit.loc[repeated, "poster_status"] = "duplicate_image_across_films"
    audit_file = AUDITS / "poster_retrieval.csv"
    if audit_file.is_file():
        prior = pd.read_csv(audit_file)
        known = prior.loc[prior.poster_status.eq("usable"), ["imdb_id", "poster_sha256"]]
        verify = known.merge(audit, on="imdb_id", suffixes=("_frozen", ""), how="left")
        if not (verify.poster_status.eq("usable") & verify.poster_sha256.eq(verify.poster_sha256_frozen)).all():
            raise RuntimeError("Poster bytes or availability differ from the saved manifest.")
    audit.to_csv(audit_file, index=False)
    sample = films.merge(audit.loc[audit.poster_status.eq("usable"), [
        "imdb_id", "width", "height", "poster_sha256",
    ]], on="imdb_id", how="inner", validate="one_to_one")
    sample.to_csv(PREPARED / "film_sample.csv", index=False)
    print(audit.poster_status.value_counts().to_string(), flush=True)


if __name__ == "__main__":
    main()
