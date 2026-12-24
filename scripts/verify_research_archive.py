"""Recount the paired news ledger and check the published December records offline."""
import hashlib
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "reports/research_archive_20261212"
NEWS = ROOT / "reports/next_eval_news_20261129.metrics.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def recount(news):
    rows = news["case_ledger"]
    check(len(rows) == len({row["id"] for row in rows}) == 200, "News census")
    counts = {"accepted": Counter(), "none": Counter()}
    changed_to = Counter()
    labels = Counter()
    for row in rows:
        gold = row["whole_sample_gold"]
        labels[gold] += 1
        direct, dual = (row["arms"][arm] for arm in ("D", "F"))
        for item in (direct, dual):
            check(item["correct"] == (item["verdict"] == gold), row["id"])
        group = "accepted" if dual["accepted_claim_count"] > 0 else "none"
        outcome = ("both_correct" if dual["correct"] else "regressed") if direct["correct"] else (
            "repaired" if dual["correct"] else "both_incorrect")
        counts[group][outcome] += 1
        if outcome == "regressed":
            changed_to[f"{gold} -> {dual['verdict']}"] += 1
    check(labels == {"REFUTED": 100, "SUPPORTED": 100}, "News label counts")
    total = counts["accepted"] + counts["none"]
    paired = news["paired"]["F_minus_D"]
    check(total == {"repaired": paired["dual_only_correct"], "regressed": paired["baseline_only_correct"],
                    "both_correct": paired["both_correct"], "both_incorrect": paired["both_incorrect"]},
          "Ledger disagrees with paired comparison")
    return {"news_sha256": digest(NEWS), "by_accepted_claim": counts,
            "all": total, "regressions_by_verdict": changed_to}


def main():
    manifest = read(ARCHIVE / "public_files.json")
    for name, expected in manifest["public_sha256"].items():
        path = (ROOT / name).resolve()
        check(path.is_relative_to(ROOT) and digest(path) == expected, name)
    counts = recount(read(NEWS))
    check(counts == read(ARCHIVE / "paired_news.json"), "Published news breakdown changed")

    # Regenerate the two review packets from the public, audited extraction outputs.
    import sys
    sys.path.insert(0, str(ROOT))
    from scripts.review_source_spans import build_packet
    results = read(ROOT / "reports/bounded_validation_20261204/summary.json")
    inputs = ROOT / "data/bounded_validation_20261204.json"
    for arm in ("old", "bounded"):
        public = read(ROOT / f"reports/source_span_review_20261207/{arm}.json")
        outputs = [row["output"] for side in ("claims", "evidence") for row in results[side][arm]]
        rebuilt = build_packet(read(inputs)["format"], {"outputs": outputs}, arm)
        provenance = public.pop("inputs")
        check(provenance["cases_sha256"] == digest(inputs) and provenance["extraction_arm"] == arm,
              f"{arm} review inputs changed")
        check(public == rebuilt, f"{arm} review differs from audited outputs")
    print(json.dumps({"public_files": len(manifest["public_sha256"]), "review_packets": 2,
                      "paired_news": counts}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
