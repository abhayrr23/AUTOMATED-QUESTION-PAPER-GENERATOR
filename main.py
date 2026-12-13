"""
Generate question papers.

    python main.py                                  # 3 sets (A, B, C) with defaults
    python main.py --sets 2 --seed 7 --out papers
    python main.py --bank my_bank.csv --config my_config.json
"""
import argparse
import csv
import os
import random
from question_paper_generator import (GenerationError, load_bank, load_config, generate_paper,
                                      paper_questions, coverage, format_text, write_docx)

ap = argparse.ArgumentParser()
ap.add_argument("--bank", default="question_bank.csv")
ap.add_argument("--config", default="config.json")
ap.add_argument("--sets", type=int, default=3)
ap.add_argument("--seed", type=int, default=None, help="same seed = same papers")
ap.add_argument("--out", default="papers")
args = ap.parse_args()

try:
    bank, config = load_bank(args.bank), load_config(args.config)
    seed = args.seed if args.seed is not None else random.randrange(10_000)
    os.makedirs(args.out, exist_ok=True)
    used, report_rows = set(), []
    for i in range(args.sets):
        name = chr(ord("A") + i)
        paper = generate_paper(bank, config, random.Random(seed * 100 + i), used)
        qs = paper_questions(paper)
        used.update(q["id"] for q in qs)
        cov = coverage(paper, bank)
        text = format_text(paper, config, name, cov)
        open(os.path.join(args.out, f"Set_{name}.txt"), "w", encoding="utf-8").write(text)
        try:
            write_docx(paper, config, name, os.path.join(args.out, f"Set_{name}.docx"))
        except ImportError:
            print("(Install python-docx to also create .docx files.)")
        for w in paper["warnings"]:
            print(f"Warning [Set {name}]: {w}")
        report_rows += [[name, q["id"], q["unit"], q["marks"], q["difficulty"], q["bloom"]] for q in qs]
        print(f"Set {name}: {len(qs)} questions, {cov['marks']} marks | units {cov['units']} "
              f"| difficulty {cov['difficulty']}")
    with open(os.path.join(args.out, "blueprint_report.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["set", "question_id", "unit", "marks", "difficulty", "bloom"])
        w.writerows(report_rows)
    print(f"\nSeed used: {seed}. Files saved in '{args.out}/'.")
except GenerationError as e:
    raise SystemExit(f"Error: {e}")
