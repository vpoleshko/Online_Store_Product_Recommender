import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import train_ranker as tr
from src.recommender.knn import ItemKNN
from src.recommender.ranker import FEATURES, CartRecommender
from src.recommender.recipes import RecipeIndex

SEED = 42
N_TRAIN, N_VAL, N_TEST = 12000, 2000, 3000
TRAIN_SUBSET = 3000
BOOTSTRAP = 2000


def per_basket(frame, score, k=5):
    frame = frame.assign(score=score)
    discounts = 1.0 / np.log2(np.arange(2, k + 2))
    precision, ndcg = [], []

    for _, g in frame.groupby("group", sort=False):
        top = g.nlargest(k, "score")["label"].to_numpy()
        ideal = np.sort(g["label"].to_numpy())[::-1][:k]
        dcg = (top * discounts[: len(top)]).sum()
        idcg = (ideal * discounts[: len(ideal)]).sum()
        precision.append(top.sum() / k)
        ndcg.append(dcg / idcg if idcg > 0 else 0.0)

    return np.array(precision), np.array(ndcg)


def order_ids_of_split(raw_dir):
    rng = np.random.default_rng(SEED)
    orders = pd.read_csv(raw_dir / "order_products__train.csv", usecols=["order_id", "product_id"])
    baskets = orders.groupby("order_id")["product_id"].apply(list)
    baskets = baskets[baskets.map(len).between(4, 40)]
    pick = rng.choice(len(baskets), size=min(N_TRAIN + N_VAL + N_TEST, len(baskets)), replace=False)
    ids = baskets.index.to_numpy()[pick]
    return ids, [baskets.iloc[i] for i in pick]


def leakage_report(raw_dir):
    ids, baskets = order_ids_of_split(raw_dir)
    parts = {
        "train": (ids[:N_TRAIN], baskets[:N_TRAIN]),
        "val": (ids[N_TRAIN : N_TRAIN + N_VAL], baskets[N_TRAIN : N_TRAIN + N_VAL]),
        "test": (ids[N_TRAIN + N_VAL :], baskets[N_TRAIN + N_VAL :]),
    }

    orders = pd.read_csv(raw_dir / "orders.csv", usecols=["order_id", "user_id", "eval_set"]).set_index("order_id")
    report = {"order_overlap": {}, "user_overlap": {}, "identical_basket_overlap": {}}

    users = {name: set(orders.loc[part[0], "user_id"]) for name, part in parts.items()}
    sets = {name: {tuple(sorted(b)) for b in part[1]} for name, part in parts.items()}

    for a, b in [("train", "test"), ("train", "val"), ("val", "test")]:
        report["order_overlap"][f"{a}&{b}"] = len(set(parts[a][0]) & set(parts[b][0]))
        report["user_overlap"][f"{a}&{b}"] = len(users[a] & users[b])
        report["identical_basket_overlap"][f"{a}&{b}"] = len(sets[a] & sets[b])

    report["eval_set_of_split_orders"] = orders.loc[ids, "eval_set"].value_counts().to_dict()
    return report, parts


def main():
    raw_dir = ROOT / "data/raw"
    leak, parts = leakage_report(raw_dir)
    print("leakage:", json.dumps(leak, indent=2))

    engine = tr.make_engine()
    train_csv = pd.read_csv(ROOT / "data/processed/train.csv")
    popularity = train_csv.groupby("product_id")["n_orders"].sum()
    knn = ItemKNN().fit(train_csv, history_users=[])
    emb_ids, emb = tr.load_embeddings(engine)
    meta = pd.read_sql("SELECT product_id, aisle_id, department_id FROM raw.products", engine).set_index("product_id")
    recipes = RecipeIndex.from_db(engine)
    recommender = CartRecommender(knn, recipes, emb_ids, emb, meta, popularity)
    booster = lgb.Booster(model_file=str(ROOT / "models/ranker.txt"))

    rng = np.random.default_rng(SEED)
    tr.load_baskets(raw_dir, N_TRAIN + N_VAL + N_TEST, rng)
    baskets = {name: part[1] for name, part in parts.items()}

    train_frame = tr.build_dataset(recommender, baskets["train"][:TRAIN_SUBSET], rng, "train")
    for basket in baskets["train"][TRAIN_SUBSET:] + baskets["val"]:
        tr.split_basket(basket, rng)
    test_frame = tr.build_dataset(recommender, baskets["test"], rng, "test")

    result = {"leakage": leak, "metrics": {}}
    per = {}

    for name, frame in [("train", train_frame), ("test", test_frame)]:
        hybrid = booster.predict(frame[FEATURES])
        popular = frame["log_pop"].to_numpy()
        knn_score = frame["knn_sum"].to_numpy()
        per[name] = {}

        for label, score in [("hybrid", hybrid), ("popular", popular), ("knn", knn_score)]:
            p, n = per_basket(frame, score)
            per[name][label] = (p, n)
            result["metrics"][f"{name}/{label}"] = {
                "baskets": int(len(p)),
                "precision@5": float(p.mean()),
                "ndcg@5": float(n.mean()),
            }

    rng_boot = np.random.default_rng(0)
    hybrid_p, popular_p = per["test"]["hybrid"][0], per["test"]["popular"][0]
    diffs = hybrid_p - popular_p
    boots = [diffs[rng_boot.integers(0, len(diffs), len(diffs))].mean() for _ in range(BOOTSTRAP)]
    result["bootstrap_hybrid_minus_popular_precision@5"] = {
        "mean_difference": float(diffs.mean()),
        "ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        "resamples": BOOTSTRAP,
    }

    saved = json.loads((ROOT / "models/ranker_metrics.json").read_text())["results"]
    hybrid_saved = next(r for r in saved if r["model"].startswith("Hybrid"))
    result["reproduces_saved_test_precision@5"] = {
        "saved": hybrid_saved["precision@5"],
        "recomputed": result["metrics"]["test/hybrid"]["precision@5"],
    }

    out = Path(__file__).with_name("uczciwosc_wynik.json")
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result["metrics"], indent=2))
    print(json.dumps(result["bootstrap_hybrid_minus_popular_precision@5"], indent=2))
    print(json.dumps(result["reproduces_saved_test_precision@5"], indent=2))


if __name__ == "__main__":
    main()
