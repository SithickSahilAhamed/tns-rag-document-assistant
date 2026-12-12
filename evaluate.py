"""Run the curated evaluation against the same Assistant used by the demo."""

import argparse
import json
import re
from pathlib import Path
from statistics import mean
from time import perf_counter

from rag import ANSWER_MODEL, EMBEDDING_MODEL, MIN_SIMILARITY, ROOT, TOP_K, Assistant


def evaluate() -> dict:
    questions = json.loads((ROOT / "evaluation" / "questions.json").read_text(encoding="utf-8"))
    assistant = Assistant.open()
    rows = []
    for case in questions:
        started = perf_counter()
        reply = assistant.ask(case["question"])
        elapsed = perf_counter() - started
        retrieved = [match.chunk.source for match in reply.matches]
        cited = {retrieved[number - 1] for number in reply.citations}
        expected = set(case["expected_sources"])
        answerable = case["expected_answer"] is not None
        expected_coverage = len(expected.intersection(retrieved)) / len(expected) if answerable else None
        answer_check = all(re.search(pattern, reply.text, re.I) for pattern in case["required_patterns"])
        passed = bool(reply.citations and answer_check) if answerable else not reply.citations
        rows.append({
            **case,
            "reply": reply.text,
            "used_excerpt": reply.used_excerpt,
            "retrieved_passages": [
                {"source": match.chunk.source, "passage": match.chunk.number, "similarity": round(match.score, 4)}
                for match in reply.matches
            ],
            "citations": list(reply.citations),
            "cited_sources": sorted(cited),
            "source_recall": expected_coverage,
            "expected_citations_covered": expected.issubset(cited) if answerable else None,
            "answer_check_passed": passed,
            "seconds": round(elapsed, 2),
        })
        print(f"{case['id']}  {'PASS' if passed else 'FAIL'}  {elapsed:5.1f}s  {reply.text}", flush=True)

    answerable_rows = [row for row in rows if row["expected_answer"] is not None]
    unsupported_rows = [row for row in rows if row["expected_answer"] is None]
    return {
        "answer_model": ANSWER_MODEL,
        "embedding_model": EMBEDDING_MODEL,
        "top_k": TOP_K,
        "minimum_similarity": MIN_SIMILARITY,
        "documents": len({chunk.source for chunk in assistant.chunks}),
        "chunks": len(assistant.chunks),
        "questions": len(rows),
        "answerable_questions": len(answerable_rows),
        "expected_sources_recalled": sum(row["source_recall"] == 1 for row in answerable_rows),
        "mean_source_recall": mean(row["source_recall"] for row in answerable_rows),
        "answer_checks_passed": sum(row["answer_check_passed"] for row in answerable_rows),
        "answers_using_excerpt": sum(row["used_excerpt"] for row in answerable_rows),
        "expected_citations_covered": sum(row["expected_citations_covered"] for row in answerable_rows),
        "unsupported_questions": len(unsupported_rows),
        "correct_abstentions": sum(row["answer_check_passed"] for row in unsupported_rows),
        "mean_question_seconds": round(mean(row["seconds"] for row in rows), 2),
        "results": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation" / "results.json")
    args = parser.parse_args()
    report = evaluate()
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "results"}, indent=2))
