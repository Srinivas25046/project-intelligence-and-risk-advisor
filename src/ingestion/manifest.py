import json
import os
import hashlib

MANIFEST_PATH = "output/ingestion_manifest.json"

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".csv", ".txt"}


def _file_hash(filepath: str) -> str:
    with open(filepath, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()[:12]


def load_manifest() -> dict:
    if not os.path.exists(MANIFEST_PATH):
        return {}

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_manifest(manifest: dict):
    os.makedirs(os.path.dirname(MANIFEST_PATH), exist_ok=True)

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)


def scan_sources(raw_dir: str) -> dict:
    """
    Generate fingerprints for all supported source documents.
    Ignore temporary files and unsupported file formats.
    """

    if not os.path.isdir(raw_dir):
        return {}

    return {
        filename: _file_hash(os.path.join(raw_dir, filename))
        for filename in sorted(os.listdir(raw_dir))
        if os.path.isfile(os.path.join(raw_dir, filename))
        and os.path.splitext(filename)[1].lower()
        in SUPPORTED_EXTENSIONS
    }


def get_new_or_changed_files(raw_dir: str) -> list[str]:
    manifest = load_manifest()

    return [
        name
        for name, digest in scan_sources(raw_dir).items()
        if manifest.get(name) != digest
    ]


def mark_ingested(raw_dir: str, filenames: list[str]):
    manifest = load_manifest()

    for filename in filenames:
        filepath = os.path.join(raw_dir, filename)
        manifest[filename] = _file_hash(filepath)

    save_manifest(manifest)


LAST_BATCH_PATH = "output/last_batch.json"


def save_last_batch(filenames: list[str]):
    """
    Record the files added or modified during the most
    recent ingestion batch.
    """

    os.makedirs(
        os.path.dirname(LAST_BATCH_PATH),
        exist_ok=True
    )

    with open(LAST_BATCH_PATH, "w", encoding="utf-8") as f:
        json.dump(filenames, f, indent=2)


def load_last_batch() -> list[str]:
    if not os.path.exists(LAST_BATCH_PATH):
        return []

    with open(LAST_BATCH_PATH, "r", encoding="utf-8") as f:
        return json.load(f)