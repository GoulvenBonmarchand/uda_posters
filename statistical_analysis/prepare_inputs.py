"""Prepare the paths expected by the original analysis without editing source data."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
DATA = PROJECT / "Data"
ARCHIVE = PROJECT / "archive"


def source_for(relative):
    if relative.name == "validation_ids.csv":
        return HERE / relative
    if relative.name == "box_office_spot_checks.csv":
        return ARCHIVE / "pilot/Data/results" / relative.name
    if relative.parent.name == "reference":
        return ARCHIVE / "previous_analysis/results" / relative.name
    if relative.parent.name == "posters":
        return DATA / "posters" / relative.name
    source, = DATA.glob("*/" + relative.name)
    return source


if __name__ == "__main__":
    manifest = HERE / ("inputs.sha256" if "--posters" in sys.argv else "tables.sha256")
    records = manifest.read_text().splitlines()
    for line in records:
        digest, name = line.split("  ", 1)
        source = source_for(Path(name))
        data = source.read_bytes()
        if source.suffix in {".csv", ".txt"}:
            data = data.replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected source content in {source}")
        target = HERE / name
        if source != target:
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)
    print(f"Prepared {len(records)} verified inputs")
