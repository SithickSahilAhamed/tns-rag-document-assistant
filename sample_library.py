"""Bundled reference library shared by the local app and the web build."""

import json
from pathlib import Path

PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
EXAMPLES = (
    {"planet": "Saturn", "question": "What are Saturn's rings made of?"},
    {"planet": "Mars", "question": "Why does Mars look red?"},
    {"planet": "Venus", "question": "Why is Venus the hottest planet?"},
    {"planet": "Neptune", "question": "How fast are Neptune's winds?"},
)
MAX_QUESTION_LENGTH = 600
ABSTENTION = "I couldn't find enough information in the documents to answer that."


def library_entries(paths: list[Path], sample: bool) -> list[dict]:
    metadata_path = paths[0].parent / "sources.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    if sample:
        order = {f"{planet.lower()}.txt": index for index, planet in enumerate(PLANETS)}
        paths = sorted(paths, key=lambda path: order.get(path.name, len(order)))
    return [
        {
            "name": path.stem.replace("_", " ").title(),
            "filename": path.name,
            "title": metadata.get(path.name, {}).get("title", path.name),
            "url": metadata.get(path.name, {}).get("url", ""),
            "preview": path.read_text(encoding="utf-8-sig") if sample and path.suffix == ".txt" else "",
        }
        for path in paths
    ]
