"""
Core logic for the Automated Question Paper Generator.

A paper is built section by section from a question bank. For every pick the
generator scores each candidate question using
  * randomness (so each paper is different),
  * a bonus for units that are under-represented so far (syllabus coverage),
  * a bonus for the difficulty level that is still below its target share,
  * a bonus for questions not used in earlier sets (little overlap between sets).
"""
import csv
import json
import random
from collections import Counter

DIFFICULTIES = ("easy", "medium", "hard")
REQUIRED_COLUMNS = {"id", "unit", "question", "marks", "difficulty", "bloom"}


class GenerationError(Exception):
    """Raised when a paper cannot be generated (shown to the user)."""


# ------------------------------------------------------------------ loading
def load_bank(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise GenerationError(f"Question bank is missing columns: {sorted(missing)}")
        bank, seen = [], set()
        for line, row in enumerate(reader, start=2):
            try:
                row["marks"], row["unit"] = int(row["marks"]), int(row["unit"])
            except ValueError:
                raise GenerationError(f"Row {line}: 'marks' and 'unit' must be whole numbers.")
            row["difficulty"] = row["difficulty"].strip().lower()
            if row["difficulty"] not in DIFFICULTIES:
                raise GenerationError(f"Row {line}: difficulty must be one of {DIFFICULTIES}.")
            key = row["question"].strip().lower()
            if key in seen:                      # drop duplicate questions
                continue
            seen.add(key)
            bank.append(row)
    if not bank:
        raise GenerationError("Question bank is empty.")
    return bank


def load_config(path):
    with open(path, encoding="utf-8") as f:
        config = json.load(f)
    validate_config(config)
    return config


def validate_config(config):
    total = sum(s["count"] * s["marks_each"] for s in config["sections"])
    if total != config["total_marks"]:
        raise GenerationError(
            f"Sections add up to {total} marks but total_marks is {config['total_marks']}.")
    if sum(config["difficulty_mix"].values()) <= 0:
        raise GenerationError("difficulty_mix must have a positive total.")


# --------------------------------------------------------------- generation
def _targets(count, mix):
    """How many questions of each difficulty (largest-remainder rounding)."""
    total = sum(mix.values())
    raw = {d: count * mix.get(d, 0) / total for d in DIFFICULTIES}
    base = {d: int(raw[d]) for d in DIFFICULTIES}
    left = count - sum(base.values())
    for d in sorted(raw, key=lambda d: raw[d] - base[d], reverse=True)[:left]:
        base[d] += 1
    return Counter(base)


def _pick(pool, count, mix, unit_counts, rng, fresh_ids):
    targets, pool, picked = _targets(count, mix), list(pool), []
    for _ in range(count):
        def score(q):
            s = rng.random()
            s += 2.0 / (1 + unit_counts[q["unit"]])        # favour uncovered units
            s += 1.5 if targets[q["difficulty"]] > 0 else 0  # favour target difficulty
            s += 3.0 if q["id"] in fresh_ids else 0          # avoid reuse across sets
            return s
        best = max(pool, key=score)
        pool.remove(best)
        picked.append(best)
        unit_counts[best["unit"]] += 1
        if targets[best["difficulty"]] > 0:
            targets[best["difficulty"]] -= 1
    return sorted(picked, key=lambda q: (q["unit"], q["id"]))


def generate_paper(bank, config, rng, exclude_ids=frozenset()):
    validate_config(config)
    unit_counts, used, warnings, sections = Counter(), set(), [], []
    for sec in config["sections"]:
        need, marks = sec["count"], sec["marks_each"]
        same_marks = [q for q in bank if q["marks"] == marks and q["id"] not in used]
        fresh = [q for q in same_marks if q["id"] not in exclude_ids]
        pool = fresh
        if len(fresh) < need:
            pool = same_marks
            if len(pool) < need:
                raise GenerationError(
                    f"{sec['name']}: needs {need} questions of {marks} marks, "
                    f"but the bank only has {len(pool)}. Add more questions.")
            warnings.append(f"{sec['name']}: reused questions from earlier sets "
                            f"(not enough unused {marks}-mark questions).")
        picked = _pick(pool, need, config["difficulty_mix"], unit_counts, rng,
                       {q["id"] for q in fresh})
        used.update(q["id"] for q in picked)
        sections.append({"config": sec, "questions": picked})

    all_units = {q["unit"] for q in bank}
    missing = all_units - set(unit_counts)
    if missing:
        warnings.append(f"Units not covered: {sorted(missing)}")
    return {"sections": sections, "warnings": warnings}


def paper_questions(paper):
    return [q for s in paper["sections"] for q in s["questions"]]


def coverage(paper, bank):
    qs = paper_questions(paper)
    return {
        "marks": sum(q["marks"] for q in qs),
        "units": {u: sum(1 for q in qs if q["unit"] == u) for u in sorted({q["unit"] for q in bank})},
        "difficulty": {d: sum(1 for q in qs if q["difficulty"] == d) for d in DIFFICULTIES},
        "bloom": dict(Counter(q["bloom"] for q in qs)),
    }


# ----------------------------------------------------------------- output
def format_text(paper, config, set_name, cov):
    w = 70
    lines = [config["institution"].center(w), config["exam"].center(w), "",
             f"Subject: {config['subject']} ({config['subject_code']})".ljust(w - 12) + f"Set: {set_name}",
             f"Time: {config['duration_minutes']} minutes".ljust(w - 20)
             + f"Max Marks: {config['total_marks']}",
             "-" * w, "General instructions: " + config.get("instructions", "Answer as directed."),
             "-" * w]
    n = 1
    for s in paper["sections"]:
        c = s["config"]
        lines += ["", f"{c['name'].upper()} - {c['title']}  "
                      f"({c['count']} x {c['marks_each']} = {c['count'] * c['marks_each']} marks)",
                  c.get("instructions", ""), ""]
        for q in s["questions"]:
            lines.append(f"Q{n}. {q['question']}  [{q['marks']}]")
            lines.append("")
            n += 1
    lines += ["-" * w, "BLUEPRINT (for the examiner)",
              "Units: " + ", ".join(f"Unit {u}: {k}" for u, k in cov["units"].items()),
              "Difficulty: " + ", ".join(f"{d}: {k}" for d, k in cov["difficulty"].items()),
              "Bloom levels: " + ", ".join(f"{b}: {k}" for b, k in sorted(cov["bloom"].items()))]
    return "\n".join(lines) + "\n"


def write_docx(paper, config, set_name, path):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
    doc = Document()
    for text, size in ((config["institution"], 16), (config["exam"], 13)):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(size)
    doc.add_paragraph(f"Subject: {config['subject']} ({config['subject_code']})    Set: {set_name}")
    doc.add_paragraph(f"Time: {config['duration_minutes']} minutes    Maximum Marks: {config['total_marks']}")
    doc.add_paragraph("General instructions: " + config.get("instructions", "Answer as directed."))
    n = 1
    for s in paper["sections"]:
        c = s["config"]
        doc.add_heading(f"{c['name']} - {c['title']} "
                        f"({c['count']} x {c['marks_each']} = {c['count'] * c['marks_each']} marks)", level=2)
        if c.get("instructions"):
            doc.add_paragraph().add_run(c["instructions"]).italic = True
        for q in s["questions"]:
            doc.add_paragraph(f"Q{n}. {q['question']}  [{q['marks']} marks]")
            n += 1
    doc.save(path)
