"""Build the static Orbit workspace with its public sample documents."""

import json
from pathlib import Path
from shutil import copyfile

from sample_library import ABSTENTION, EXAMPLES, MAX_QUESTION_LENGTH, library_entries
from topic import AMBIGUOUS_TERMS, GREETING, SPACE_TERMS, TOPIC_REDIRECT

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
PUBLISH = ROOT / "dist"


def main() -> None:
    library = library_entries(sorted((ROOT / "documents").glob("*.txt")), sample=True)
    data = {
        "library": library,
        "examples": EXAMPLES,
        "limit": MAX_QUESTION_LENGTH,
        "abstention": ABSTENTION,
        "redirect": TOPIC_REDIRECT,
        "topic": {
            "greeting": GREETING.pattern,
            "astronomy": SPACE_TERMS.pattern,
            "ambiguous": AMBIGUOUS_TERMS.pattern,
        },
    }

    PUBLISH.mkdir(exist_ok=True)
    image_dir = PUBLISH / "app" / "static"
    image_dir.mkdir(parents=True, exist_ok=True)
    copyfile(ROOT / "static" / "saturn-cassini.jpg", image_dir / "saturn-cassini.jpg")
    for filename in ("workspace.css", "workspace.js", "web.mjs", "search.mjs"):
        copyfile(FRONTEND / filename, PUBLISH / filename)
    (PUBLISH / "catalog.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    workspace = (FRONTEND / "workspace.html").read_text(encoding="utf-8")
    (PUBLISH / "index.html").write_text(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Explore the planets and inspect the NASA reference passages behind each answer.">
  <meta name="theme-color" content="#f8f8fc">
  <title>Orbit — Document Q&amp;A</title>
  <link rel="stylesheet" href="./workspace.css">
  <style>body {{ margin: 0; }} .startup {{ padding: 1.5rem; }}</style>
  <script type="module" src="./web.mjs"></script>
</head>
<body>
  <p class="startup" role="status">Loading the planet library…</p>
  <div id="orbit-web" hidden>{workspace}</div>
  <noscript><p class="startup">Enable JavaScript to search the planet library.</p></noscript>
</body>
</html>
""",
        encoding="utf-8",
    )
    print(f"Built {len(library)} references in {PUBLISH}")


if __name__ == "__main__":
    main()
