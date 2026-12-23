#!/usr/bin/env python3
"""Shared statistics for the public data build. Standard library only.

Every interval here is a percentile bootstrap resampling MANUSCRIPT CLUSTERS,
because relations drawn from the same manuscript are not independent. The seed
is fixed so the build is byte-deterministic.
"""
from __future__ import annotations
import csv, hashlib, json, pathlib, random
from collections import defaultdict

BOOT = 4000
SEED = 20261222


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def cluster_ci(clusters: dict, stat=mean, boot=BOOT, seed=SEED):
    """Percentile CI over cluster resamples. `clusters` maps key -> [values]."""
    keys = sorted(clusters)
    flat = [v for k in keys for v in clusters[k]]
    point = stat(flat)
    if point is None or not keys:
        return {"value": point, "ci95": [None, None], "n": 0, "n_clusters": 0}
    rng = random.Random(seed)
    vals = []
    for _ in range(boot):
        pick = [clusters[keys[rng.randrange(len(keys))]] for _ in keys]
        s = stat([v for c in pick for v in c])
        if s is not None:
            vals.append(s)
    vals.sort()
    lo = vals[int(0.025 * len(vals))] if vals else None
    hi = vals[int(0.975 * len(vals))] if vals else None
    n = len([v for v in flat if v is not None])
    return {"value": point, "ci95": [lo, hi], "n": n, "n_clusters": len(keys)}


def paired_cluster_diff(ca: dict, cb: dict, boot=BOOT, seed=SEED):
    """Cluster-paired difference a - b, with a percentile CI.

    Both arms are measured on the same manuscripts, so clusters are resampled
    once and both arms recomputed inside each resample. This is what makes the
    contrast paired; an unpaired interval would be wider and wrong here.
    """
    keys = sorted(set(ca) | set(cb))
    pa, pb = mean([v for k in keys for v in ca.get(k, [])]), \
             mean([v for k in keys for v in cb.get(k, [])])
    if pa is None or pb is None:
        return {"diff": None, "ci95": [None, None], "separated": False}
    rng = random.Random(seed)
    diffs = []
    for _ in range(boot):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        va = mean([v for k in pick for v in ca.get(k, [])])
        vb = mean([v for k in pick for v in cb.get(k, [])])
        if va is not None and vb is not None:
            diffs.append(va - vb)
    diffs.sort()
    lo = diffs[int(0.025 * len(diffs))] if diffs else None
    hi = diffs[int(0.975 * len(diffs))] if diffs else None
    return {"diff": pa - pb, "ci95": [lo, hi], "n_clusters": len(keys),
            "separated": bool(lo is not None and hi is not None and (lo > 0 or hi < 0))}


def youden_j(tpr, fpr):
    return None if tpr is None or fpr is None else tpr - fpr


def balanced_accuracy(tpr, fpr):
    return None if tpr is None or fpr is None else (tpr + (1 - fpr)) / 2


def B(x):
    """CSV boolean with an explicit missing state."""
    if x in ("", "None", None):
        return None
    return x == "True"


def read_csv(path):
    with open(path) as fh:
        return list(csv.DictReader(fh))
