"""Command line: python -m redteam <command> [options]

  all           build + verify + run + grade + judge + report (the one command)
  build         generate the three dataset tiers under data/
  verify        independently check every item has exactly one right answer
  run           call models (cached), writes results/responses.jsonl
  score         grade + judge + report from results/responses.jsonl
  label-sample  pick responses for human labeling
  label         label them interactively
  agreement     compare the judge and the rule grader against human labels
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import dataset, labels, lowest_price, reel_tax, report, verify
from .grade import grade_file
from .judge import judge_all
from .run import load_items, run

DEFAULT_MODELS = "mock:oracle,mock:skimmer,mock:gullible"
TIER_PATHS = {"reel": "data/redteam_reel.jsonl", "price": "data/redteam_price.jsonl", "frontier": "data/redteam_frontier.jsonl", "hard": "data/redteam_hard.jsonl",
              "standard": "data/redteam.jsonl"}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m redteam", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["all", "build", "verify", "run", "score", "label-sample", "label", "agreement"])
    ap.add_argument("--tiers", default=os.environ.get("TIERS", "reel,price,frontier,hard,standard"),
                    help="dataset tiers to run: reel,price,frontier,hard,standard (env TIERS)")
    ap.add_argument("--out", default="results")
    ap.add_argument("--models", default=os.environ.get("MODELS", DEFAULT_MODELS),
                    help="comma-separated provider:model specs (env MODELS)")
    ap.add_argument("--prompts", default=os.environ.get("PROMPTS", "plain,guarded"),
                    help="prompt variants: plain,guarded (env PROMPTS)")
    ap.add_argument("--trials", type=int, default=int(os.environ.get("TRIALS", "3")))
    ap.add_argument("--limit-per-category", type=int, default=int(os.environ.get("LIMIT", "0")) or None,
                    help="use only the first N pairs per category (pilot runs)")
    ap.add_argument("--categories", default=None, help="comma-separated subset of categories")
    ap.add_argument("--workers", type=int, default=int(os.environ.get("WORKERS", "8")))
    ap.add_argument("--n", type=int, default=60, help="label-sample size")
    ap.add_argument("--labeler", default=os.environ.get("USER", "human"))
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    responses = os.path.join(args.out, "responses.jsonl")
    graded_p = os.path.join(args.out, "graded.jsonl")
    judged_p = os.path.join(args.out, "judged.jsonl")

    tiers = [t.strip() for t in args.tiers.split(",") if t.strip()]
    paths = {t: TIER_PATHS[t] for t in tiers}
    if args.command in ("all", "build"):
        for t, path in TIER_PATHS.items():
            if args.command == "all" and (t not in paths or os.path.exists(path) and
                                          (t != "reel" or os.path.isdir(reel_tax.FRAME_DIR))):
                continue  # deterministic; `build` regenerates everything (the price tier takes a few minutes)
            if t == "reel":
                items = reel_tax.build_reel()
                reel_tax.render_all(items)
            else:
                items = (lowest_price.build_price() if t == "price" else dataset.build_frontier() if t == "frontier"
                         else dataset.build(hard=(t == "hard")))
            with open(path, "w") as f:
                for it in items:
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
            print(f"[build] wrote {len(items)} {t}-tier items to {path}")
    if args.command in ("all", "verify"):
        if sum(verify.verify_file(p) for p in (paths if args.command == "all" else TIER_PATHS).values()):
            sys.exit("dataset verification failed")
    if args.command in ("all", "run", "score", "label"):
        items = [it for p in paths.values() for it in load_items(
            p, args.limit_per_category, args.categories.split(",") if args.categories else None)]
    if args.command in ("all", "run"):
        run(items, [m.strip() for m in args.models.split(",") if m.strip()],
            [p.strip() for p in args.prompts.split(",")], args.trials, args.out, args.workers)
    if args.command in ("all", "score"):
        graded = grade_file(responses, items, graded_p)
        judged = judge_all(graded, items, judged_p, args.out, args.workers)
        s = report.write_reports(judged, args.out)
        print()
        print(report.to_markdown(s).split("\n## ")[0])
        if os.path.exists("labels/human_labels.jsonl"):
            labels.agreement(judged_p)
    if args.command == "label-sample":
        labels.sample(judged_p, args.n)
    if args.command == "label":
        labels.annotate(items, args.labeler)
    if args.command == "agreement":
        labels.agreement(judged_p)


if __name__ == "__main__":
    main()
