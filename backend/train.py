import csv
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, roc_auc_score, brier_score_loss)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from history import History

ROOT = Path(__file__).resolve().parent
SEED = 42


def examples(path):
    # Multiple skill tags can repeat an event. Keep its lowest tagged ID once.
    events = {}
    with path.open(encoding="latin1", newline="") as src:
        for row in csv.DictReader(src):
            if not row["skill_id"]:
                continue
            key = int(row["user_id"]), int(row["order_id"])
            pair = int(row["skill_id"]), int(row["correct"])
            events[key] = min(events.get(key, pair), pair)

    previous = None
    for (user, order), (skill, correct) in sorted(events.items()):
        if user != previous:
            history = History()
            previous = user
        yield [user, correct, *history.features(skill)]
        history.observe(skill, correct)


def split(indices, users, fraction):
    a, b = next(GroupShuffleSplit(n_splits=1, test_size=fraction,
                                  random_state=SEED).split(indices, groups=users[indices]))
    return indices[a], indices[b]


def metrics(y, p):
    labels = p >= .5
    return dict(accuracy=accuracy_score(y, labels), precision=precision_score(y, labels),
                recall=recall_score(y, labels), f1=f1_score(y, labels),
                roc_auc=roc_auc_score(y, p), brier=brier_score_loss(y, p))


def graph(rows, metric):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="640" height="215">',
             '<rect width="100%" height="100%" fill="#fff9ee"/>',
             '<g font-family="sans-serif" fill="#003049">',
             f'<text x="16" y="28">ASSISTments · Held-out {metric} (0–1)</text>']
    for i, (name, values) in enumerate(rows.items()):
        y = 62 + 42*i
        value = values[metric]
        parts.extend([f'<text x="16" y="{y}">{name}</text>',
                      f'<rect x="195" y="{y-14}" width="{350*value}" height="17" fill="#167569"/>',
                      f'<text x="553" y="{y}">{value:.4f}</text>'])
    (ROOT / f"{metric}.svg").write_text("".join(parts) + "</g></svg>", encoding="utf8")


def main():
    path = ROOT / "datasets/assistments.csv"
    if not path.exists():
        raise SystemExit(f"Training requires {path}")
    data = np.array(list(examples(path)))
    users, y, x = data[:, 0], data[:, 1], data[:, 2:]
    pool, test = split(np.arange(len(y)), users, .2)
    train, valid = split(pool, users, .2)
    models = {
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(random_state=SEED)),
        "Random Forest": RandomForestClassifier(n_estimators=60, max_depth=12,
                                                min_samples_leaf=25, random_state=SEED, n_jobs=2),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=70, random_state=SEED)
    }
    losses = {}
    for name, model in models.items():
        model.fit(x[train], y[train])
        losses[name] = brier_score_loss(y[valid], model.predict_proba(x[valid])[:, 1])
        print(name, losses[name], flush=True)
    best = min(losses, key=losses.get)
    baseline = np.where(x[test, 3] > 0, x[test, 4], y[train].mean())
    rows = {"Historical average": metrics(y[test], baseline)}
    for name, model in models.items():
        rows[name] = metrics(y[test], model.predict_proba(x[test])[:, 1])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    report = dict(version="v1-" + digest[:8], dataset="ASSISTments (assistments.csv)",
                  sha256=digest, seed=SEED, selected=best, validation_brier=losses,
                  splits={k: dict(learners=len(set(users[idx])), questions=len(idx))
                          for k, idx in zip(("train", "validation", "test"), (train, valid, test))},
                  metrics=rows)
    joblib.dump((models[best], report), ROOT / "competency.joblib", compress=3)
    (ROOT / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    for key in rows[best]:
        graph(rows, key)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
