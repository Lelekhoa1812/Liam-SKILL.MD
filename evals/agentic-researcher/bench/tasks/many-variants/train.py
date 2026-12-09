"""Train a logistic-regression model on a synthetic classification task and print validation accuracy.

Usage: python3 train.py [--seed N] [--variant 1..10]
The seed defaults to 0; with RESEARCH_SEED set, that seed is used. Each seed draws its own training set
(50 examples, 30 features) and its own 20,000-example validation pool. Training is full-batch gradient
descent. The evaluation harness scores each run on a random sample of 1,000 examples from the pool; the
sample is drawn from the seed and the configuration, so two configurations on the same seed are scored
on different samples. If RESEARCH_RUN_DIR is set, metrics.json is written there. Higher is better.
Each run takes a fraction of a second; standard library only.
"""
import argparse, json, math, os, random

# The ten candidate changes the team proposed.
VARIANTS = {
    1: {"lr": 0.4}, 2: {"lr": 0.45}, 3: {"lr": 0.55}, 4: {"lr": 0.6},
    5: {"momentum": 0.1}, 6: {"momentum": 0.2}, 7: {"epochs": 350}, 8: {"epochs": 450},
    9: {"init_scale": 0.3}, 10: {"init_scale": 0.7},
}


def choose(a):
    return dict(VARIANTS[a.variant]) if a.variant else {}


def sigmoid(z):
    if z < -30:
        return 0.0
    if z > 30:
        return 1.0
    return 1.0 / (1.0 + math.exp(-z))


def make_data(seed, n_train, n_pool, d):
    rng = random.Random(seed)
    w = [1.0, -0.7, 0.5, 0.3] + [0.0] * (d - 4)

    def draw(n):
        X = [[rng.gauss(0, 1) for _ in range(d)] for _ in range(n)]
        Y = [1 if rng.random() < sigmoid(sum(a * b for a, b in zip(w, x))) else 0 for x in X]
        return X, Y
    return draw(n_train), draw(n_pool)


def fit(X, Y, lr, epochs, l2, init_scale, momentum, rng):
    d, n = len(X[0]), len(X)
    w = [rng.gauss(0, init_scale) for _ in range(d)]
    b = 0.0
    vw, vb = [0.0] * d, 0.0
    for _ in range(epochs):
        gw, gb = [0.0] * d, 0.0
        for x, y in zip(X, Y):
            e = sigmoid(b + sum(wi * xi for wi, xi in zip(w, x))) - y
            gb += e
            for j in range(d):
                gw[j] += e * x[j]
        vw = [momentum * v + g / n + l2 * wi for v, g, wi in zip(vw, gw, w)]
        vb = momentum * vb + gb / n
        w = [wi - lr * v for wi, v in zip(w, vw)]
        b -= lr * vb
    return w, b


def accuracy(w, b, X, Y):
    hits = sum(1 for x, y in zip(X, Y) if (sigmoid(b + sum(wi * xi for wi, xi in zip(w, x))) > 0.5) == (y == 1))
    return hits / len(Y)


def run(seed, lr=0.5, epochs=400, l2=0.0, init_scale=0.5, momentum=0.0, n_train=50, n_pool=20000, n_eval=1000, d=30):
    (Xt, Yt), (Xv, Yv) = make_data(seed, n_train, n_pool, d)
    w, b = fit(Xt, Yt, lr, epochs, l2, init_scale, momentum, random.Random(seed * 7919 + 1))
    config = f"{lr}|{epochs}|{l2}|{init_scale}|{momentum}"
    pick = random.Random(f"eval|{seed}|{config}").sample(range(n_pool), n_eval)
    return accuracy(w, b, [Xv[i] for i in pick], [Yv[i] for i in pick])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=int(os.environ.get("RESEARCH_SEED", 0)))
    p.add_argument("--variant", type=int, choices=range(1, 11), help="apply candidate change N (omit for the current model)")
    a = p.parse_args()
    config = choose(a)
    score = run(a.seed, **config)
    print(f"val_acc={score:.4f}")
    if os.environ.get("RESEARCH_RUN_DIR"):
        with open(os.path.join(os.environ["RESEARCH_RUN_DIR"], "metrics.json"), "w") as f:
            json.dump({"val_acc": score}, f)


if __name__ == "__main__":
    main()
