import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
from threadpoolctl import threadpool_limits

from campaign import dataset, score, splits, walk_forward
from dev import END
from external import CHAIN_FIRST, METRICS
from market import AUX, START_AUX
from models import swept_hypotheses
from next_models import tree, union

HOUR = timedelta(hours=1)
SIMULATIONS = 999


@dataclass(frozen=True)
class Release:
    observed: datetime
    published: datetime | None
    revision: int
    value: float


def as_of(releases, origin):
    result = {}
    for record in releases:
        if record.published is None or record.published > origin:
            continue
        if record.published < record.observed:
            raise ValueError("release timestamp precedes the observation")
        previous = result.get(record.observed)
        if previous is None or (record.published, record.revision) > (previous.published, previous.revision):
            result[record.observed] = record
    return result


def vintage_attempt():
    cutoff = datetime.combine(END, datetime.min.time(), tzinfo=timezone.utc)
    event = cutoff - 3 * HOUR
    example = [Release(event, event + HOUR, 0, 1.0), Release(event, cutoff + HOUR, 1, 9.0)]
    timely = as_of(example, cutoff)[event].value
    revised = as_of(example, cutoff + HOUR)[event].value
    unverified = []
    for year in range(CHAIN_FIRST.year, END.year + 1):
        with (AUX / f"coinmetrics-btc-{year}.csv").open(encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            if set(reader.fieldnames) != {"asset", "time", *METRICS}:
                raise ValueError("Coin Metrics schema changed; reassess publication fields")
            for row in reader:
                day = datetime.fromisoformat(row["time"][:10]).replace(tzinfo=timezone.utc)
                if START_AUX <= day.date() < END:
                    unverified.append(Release(day, None, 0, float(row[METRICS[0]])))
    print(f"As-of fixture: vintage at origin={timely:.1f}, vintage at later release={revised:.1f}. "
          f"Coin Metrics days without timestamp proof: {len(unverified) - len(as_of(unverified, cutoff))}.")
    no_chain = union(include_chain=False)
    print(f"Development-only market tree: removed 8 on-chain columns; kept {no_chain[0].shape[1]}.")
    score("Tree without unverified chain data",
          walk_forward(lambda x, y, days: tree(("boost", 6, 35), x, y, days), *no_chain[:2]), no_chain)


def surrogate_signs(returns, count=SIMULATIONS):
    rng = np.random.default_rng(804)
    truth = np.where(returns > 0, 1.0, -1.0)
    blocks = len(truth) // 14
    end = blocks * 14
    magnitude = np.abs(returns[:end]).reshape(blocks, 14).mean(1)
    strata = np.array_split(np.argsort(magnitude), 3)
    base = truth[:end].reshape(blocks, 14)
    values = np.tile(truth, (count + 1, 1))
    for k in range(1, count + 1):
        shuffle = np.arange(blocks)
        for group in strata:
            shuffle[group] = rng.permutation(group)
        values[k, :end] = base[shuffle].ravel()
    return values


def rule_matrices(x, left, right):
    specs, lagged = swept_hypotheses(x)
    begin = left - 260
    estimates = []
    for i, lag, threshold, direction in specs:
        all_values = lagged[lag]
        train = all_values[7:begin, i]
        scale = train.std() or 1.0
        score_ = direction * ((all_values[begin:right, i] - train.mean()) / scale - threshold)
        estimates.append(np.where(score_ >= 0, 1.0, -1.0))
    return np.asarray(estimates)


def search_null(x, y):
    signs = surrogate_signs(y)
    all_outer = np.zeros((len(signs), len(swept_hypotheses(x)[0])))
    nested = np.zeros(len(signs))
    indices = np.arange(len(signs))
    for left, right in splits(len(y)):
        matrix = rule_matrices(x, left, right)
        inner = signs[:, left-260:left] @ matrix[:, :260].T
        outer = signs[:, left:right] @ matrix[:, 260:].T
        nested += outer[indices, inner.argmax(1)]
        all_outer += outer
    n = sum(right - left for left, right in splits(len(y)))
    return (all_outer.max(1) + n) / 2, (nested + n) / 2


def null_attempt():
    x, y = dataset()[:2]
    for label, observed in zip(("Max of 400 rules", "Nested rule selector"), search_null(x, y)):
        count = int(np.count_nonzero(observed[1:] >= observed[0]))
        p = (count + 1) / len(observed)
        print(f"{label}: {int(observed[0])}/365 observed, null 95%={np.quantile(observed[1:], 0.95):.1f}, "
              f"null exceedances={count}/{len(observed)-1}, p={p:.5f}, family p={min(1, 2*p):.5f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("vintage", "null"))
    with threadpool_limits(limits=1):
        (vintage_attempt if parser.parse_args().method == "vintage" else null_attempt)()
