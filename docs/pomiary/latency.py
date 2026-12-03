import json
import statistics
import sys
import time
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8770"


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read())


def post(path, body):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def find(q):
    return get("/api/search?q=" + urllib.parse.quote(q) + "&limit=1")[0]["product_id"]


carts = [
    ["banana", "strawberries", "limes", "organic whole milk"],
    ["spaghetti", "grape tomatoes", "grated parmesan cheese", "ground beef"],
    ["eggs", "unsalted butter", "all purpose flour", "whole milk", "sugar"],
    ["chicken breast", "rice", "broccoli"],
    ["avocado", "limes", "cilantro", "tortillas", "tomatoes", "yellow onion"],
    ["greek yogurt", "blueberries"],
    ["bread", "peanut butter"],
    ["pasta", "tomato sauce", "garlic", "olive oil", "basil", "mozzarella cheese"],
]
carts = [[find(q) for q in cart] for cart in carts]

queries = ["eggs", "milk", "spaghetti", "gluten free bread", "something for my dog", "ice cream", "tomato", "chicken"]

for _ in range(3):
    post("/api/recommend", {"product_ids": carts[0], "k": 10})
    get("/api/search?q=warmup&limit=24")


def measure(fn, rounds):
    times = []
    for _ in range(rounds):
        started = time.perf_counter()
        fn()
        times.append((time.perf_counter() - started) * 1000)
    times.sort()
    return {
        "n": len(times),
        "p50_ms": round(statistics.median(times), 1),
        "p95_ms": round(times[int(len(times) * 0.95) - 1], 1),
        "max_ms": round(times[-1], 1),
    }


results = {}
runs = []
for _ in range(6):
    for cart in carts:
        runs.append(cart)
index = iter(range(len(runs)))
results["recommend (ranker + recipes)"] = measure(
    lambda: post("/api/recommend", {"product_ids": runs[next(index) % len(runs)], "k": 10}), len(runs)
)

qs = []
for _ in range(6):
    qs += queries
qi = iter(range(len(qs)))
results["search (embeddings + word match)"] = measure(
    lambda: get("/api/search?q=" + urllib.parse.quote(qs[next(qi) % len(qs)]) + "&limit=24"), len(qs)
)

print(json.dumps(results, indent=2))
