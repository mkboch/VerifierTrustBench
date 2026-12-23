#!/usr/bin/env python3
"""Audit what the published cluster labels actually leak.

This exists because the release previously claimed that a cluster label could
"never be linked to a manuscript, not even by someone who later obtains the
manuscript list". That claim is false and is withdrawn. This module measures
the real exposure instead of asserting its absence.

Two attacks are run against the PUBLIC files only:

  1. Cluster-size fingerprinting. The legacy per-cell release
     (docs/data/fair_scoring_cells.json) publishes its own cluster labels and a
     relation count per cluster. The v2 release publishes E0 response counts,
     which are exactly twice the relation count. The size-class partition is
     therefore shared between the two releases.

  2. Cross-release linkage. Adding the per-system detection ordering narrows
     each v2 cluster to a small set of legacy clusters - and the legacy file
     publishes a DOMAIN per cluster, so a successful link discloses the
     cluster's research domain.

Nothing here needs restricted material: that is the point. The anonymity-set
calculation against the corpus list is done separately, by the maintainer, with
the restricted frame.
"""
from __future__ import annotations
import collections
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = ["qwen38_27", "qwen36_27", "gemma4_12", "granite42_30", "qwen3_8"]


def _n(x):
    return 0 if x is None else int(x)


def audit(sufficient, legacy):
    f = legacy["fields"]
    ix = {n: i for i, n in enumerate(f)}
    leg = collections.defaultdict(
        lambda: {"rel": set(), "dom": set(), "hit": collections.Counter()})
    for r in legacy["cells"]:
        m = r[ix["cluster"]]
        leg[m]["rel"].add(r[ix["relation"]])
        leg[m]["dom"].add(r[ix["domain"]])
        leg[m]["hit"][r[ix["system"]]] += _n(r[ix["e0_hit"]])

    ids = sufficient["cluster_ids"]
    per = sufficient["verifier_deterministic"]["per_model"]
    new = {c: {"E0_n": per["qwen38_27"]["clusters"][c]["E0_n"],
               "det": {m: per[m]["clusters"][c]["E0_detected"] for m in MODELS}}
           for c in ids}

    size_legacy = collections.Counter(len(v["rel"]) for v in leg.values())
    size_new = collections.Counter(v["E0_n"] for v in new.values())
    doubling = {k * 2: v for k, v in size_legacy.items()} == dict(size_new)

    cand = {c: [m for m, v in leg.items() if len(v["rel"]) * 2 == new[c]["E0_n"]]
            for c in ids}

    def order(vals):
        return sorted(range(len(vals)), key=lambda i: -vals[i])

    narrowed = {}
    for c in ids:
        keep = [m for m in cand[c]
                if order([new[c]["det"][s] for s in MODELS])
                == order([leg[m]["hit"].get(s, 0) for s in MODELS])]
        narrowed[c] = keep or cand[c]

    domains = {c: sorted({d for m in narrowed[c] for d in leg[m]["dom"]})
               for c in ids}
    uniq = [c for c in ids if len(narrowed[c]) == 1]
    one_domain = [c for c in ids if len(domains[c]) == 1]

    return {
        "what_this_is": (
            "A measurement of what the published cluster labels leak, run "
            "against the public files only. It replaces a withdrawn claim that "
            "they leak nothing."),
        "attack_1_size_fingerprint": {
            "legacy_relation_count_classes": dict(sorted(size_legacy.items())),
            "v2_E0_count_classes": dict(sorted(size_new.items())),
            "v2_counts_are_exactly_twice_legacy": doubling,
            "finding": (
                "The size-class partition is SHARED between the two public "
                "releases. Each v2 cluster can be matched to the legacy "
                "clusters of the corresponding size; the classes here are not "
                "singletons, so size alone does not identify a cluster."),
            "candidates_by_size_alone": dict(sorted(
                collections.Counter(len(v) for v in cand.values()).items())),
        },
        "attack_2_cross_release_linkage": {
            "candidates_after_detection_ordering": dict(sorted(
                collections.Counter(len(v) for v in narrowed.values()).items())),
            "n_clusters_linked_uniquely": len(uniq),
            "n_clusters_with_domain_narrowed_to_one": len(one_domain),
            "n_clusters": len(ids),
            "finding": (
                f"{len(uniq)} of {len(ids)} v2 clusters link to a single legacy "
                f"cluster, and {len(one_domain)} of {len(ids)} have their "
                f"research DOMAIN narrowed to one value, because the legacy "
                f"per-cell release publishes a domain per cluster. This is a "
                f"real reduction in anonymity and was not disclosed before."),
        },
        "what_is_actually_protected": [
            "No manuscript identifier, title, author or arXiv id appears in any "
            "public file of this release.",
            "The c01..c21 ordering is fixed by a secret salt held in restricted "
            "storage, so the labels do not carry an ordering an attacker can "
            "reconstruct from public information alone.",
            "No per-response row, excerpt or model prose is published.",
        ],
        "what_is_NOT_guaranteed": [
            "Cluster labels are NOT guaranteed unlinkable. Cluster-size "
            "fingerprints are shared with the legacy per-cell release, and "
            "combining the two releases links some clusters and discloses "
            "their domain.",
            "Anonymity is NOT guaranteed against an adversary who obtains the "
            "manuscript list. Relation counts and domains partition the corpus "
            "into small groups, and some clusters fall into a group of one.",
            "This audit bounds what WAS tried. It is not a proof that no "
            "better attack exists.",
        ],
        "withdrawn_claim": (
            "WITHDRAWN: 'no label can be linked to a manuscript - not even by "
            "someone who later obtains the manuscript list.' It is false, and "
            "the measurements above show why."),
    }


def main():
    D = ROOT / "docs" / "data"
    s = json.loads((D / "v2" / "sufficient.json").read_text())
    legacy = json.loads((D / "fair_scoring_cells.json").read_text())
    print(json.dumps(audit(s, legacy), indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
