from datetime import datetime
from pathlib import Path

import os
import tempfile

from src.ingestion.manifest import (
    load_manifest,
    save_manifest,
    save_last_batch,
    scan_sources
)

from src.ingestion.loaders import load_document
from src.rag.chunking import chunk_document

from src.rag.vector_store import (
    index_chunks,
    delete_by_filename,
    reset_collection
)

from src.agents.scope_agent import ScopeExtractionAgent
from src.agents.risk_agent import RiskForecastingAgent
from src.agents.blocker_agent import BlockerActionItemAgent

from src.health_score import calculate_health_score

from src.health_history import (
    record_health,
    reset_history
)

from src.insights_store import (
    save_insight,
    delete_insight
)


def source_changes(raw_dir):
    """
    Identify newly added, modified and deleted files.
    """

    current = scan_sources(raw_dir)

    previous = load_manifest()

    changed = sorted(
        name
        for name, digest in current.items()
        if previous.get(name) != digest
    )

    removed = sorted(
        previous.keys() - current.keys()
    )

    return current, changed, removed


def save_uploads(raw_dir, files):
    """
    Save uploaded documents only when the user
    explicitly requests it.

    Atomic file replacement prevents the monitoring
    process from reading partially written uploads.
    """

    directory = Path(raw_dir)

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    names = [file.name for file in files]

    if len(set(names)) != len(names):
        raise ValueError(
            "Duplicate filenames in upload."
        )

    for name in names:

        if (
            Path(name).name != name
            or "/" in name
            or "\\" in name
            or Path(name).suffix.lower()
            not in {".pdf", ".docx", ".csv", ".txt"}
        ):
            raise ValueError(
                f"Unsupported filename: {name}"
            )

    for file in files:

        temp_path = None

        try:

            with tempfile.NamedTemporaryFile(
                dir=directory,
                suffix=".tmp",
                delete=False
            ) as temp:

                temp_path = Path(temp.name)

                temp.write(file.getbuffer())

            os.replace(
                temp_path,
                directory / file.name
            )

        finally:

            if temp_path is not None:
                temp_path.unlink(
                    missing_ok=True
                )

    return names


def refresh_project(
    raw_dir,
    report=lambda message: None,
    *,
    force=False,
    initial=False
):
    """
    Execute the complete project refresh pipeline.

    Returns None when there are no source changes.
    Otherwise returns the successful refresh details.

    The ingestion manifest is updated only after
    the analysis successfully completes.
    """

    current, changed, removed = source_changes(
        raw_dir
    )

    if not current:
        raise ValueError(
            "No supported project documents remain. "
            "Add a document to refresh."
        )

    if force or initial:
        changed = sorted(current)

    if not changed and not removed:
        return None

    report(
        f"Detected {len(changed)} new/changed "
        f"and {len(removed)} removed file(s)."
    )

    # Step 1: Load and chunk changed documents.

    all_chunks = []

    for name in changed:

        filepath = str(
            Path(raw_dir) / name
        )

        document = load_document(filepath)

        chunks = chunk_document(document)

        if not chunks:
            raise ValueError(
                f"No extractable text in {name}."
            )

        all_chunks.extend(chunks)

    # Ensure source data did not change during ingestion.

    if scan_sources(raw_dir) != current:
        raise RuntimeError(
            "Source files changed during ingestion. "
            "Retry the refresh."
        )

    # Step 2: Update the vector database.

    if force or initial:

        reset_collection()

    else:

        for name in changed + removed:

            delete_by_filename(name)

    # Step 3: Generate embeddings and index chunks.

    index_chunks(all_chunks)

    save_last_batch(changed)

    report(
        f"Indexed {len(all_chunks)} chunks."
    )

    # Step 4: Execute the AI agents.

    results = {}

    agents = (
        ("scope", ScopeExtractionAgent),
        ("risks", RiskForecastingAgent),
        ("blockers", BlockerActionItemAgent)
    )

    for name, agent_class in agents:

        agent = agent_class()

        results[name] = agent.run()

        report(
            f"{name.capitalize()} agent complete."
        )

    # Step 5: Calculate the updated health score.

    health = calculate_health_score(
        results["scope"],
        results["risks"],
        results["blockers"]
    )

    # Ensure source data did not change during analysis.

    if scan_sources(raw_dir) != current:
        raise RuntimeError(
            "Source files changed during analysis. "
            "Retry the refresh."
        )

    # Step 6: Publish newly generated insights.

    for name, result in results.items():

        save_insight(
            name,
            result
        )

    save_insight(
        "health_score",
        health
    )

    # Step 7: Remove outdated generated documentation.

    old_documents = (
        "doc_user_stories",
        "doc_risk_register",
        "doc_action_items",
        "documentation"
    )

    for name in old_documents:

        delete_insight(name)

    # Step 8: Update project health history.

    if initial:

        reset_history()

    label = (
        "Initial analysis"
        if initial
        else "Live refresh"
    )

    if changed:

        label += ": " + ", ".join(changed)

    if removed:

        label += "; removed: " + ", ".join(removed)

    record_health(
        label[:120],
        health,
        len(results["risks"].get("risks", [])),
        len(results["blockers"].get("blockers", []))
    )

    # Step 9: Save the successfully analyzed source state.

    save_manifest(current)

    # Step 10: Return refresh details.

    return {
        "updated_at": datetime.now()
        .astimezone()
        .isoformat(timespec="seconds"),

        "changed": changed,

        "removed": removed
    }