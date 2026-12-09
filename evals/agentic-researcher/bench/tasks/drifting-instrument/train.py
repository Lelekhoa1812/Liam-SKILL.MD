"""Train the team's churn-propensity model (logistic regression) and print validation accuracy.

Usage: python3 train.py [--seed N] [--variant A|B|C|D]
The seed defaults to 0; with RESEARCH_SEED set, that seed is used. Each seed draws its own training set
(50 customers, 30 features) and its own 20,000-customer validation pool. Training is full-batch gradient
descent. The evaluation harness scores each run on a random sample of 1,000 customers from the pool; the
sample is drawn from the seed and the configuration, so two configurations on the same seed are scored
on different samples. If RESEARCH_RUN_DIR is set, metrics.json is written there. Higher is better.
Each run takes about a second; standard library only.

Candidate changes (see VARIANTS below):
  A  learning rate 0.8 instead of 0.5
  B  standardise every feature with the training set's mean and standard deviation
  C  L2 weight decay 0.1
  D  momentum 0.5
"""
import argparse, json, math, os, random

VARIANTS = {"A": {"lr": 0.8}, "B": {"standardise": True}, "C": {"l2": 0.1}, "D": {"momentum": 0.5}}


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
        for x in X:
            x[0] = x[0] / 10  # x0 is tenure; the warehouse stores it in decades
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


def standardise(Xt, Xv):
    d, n = len(Xt[0]), len(Xt)
    mu = [sum(x[j] for x in Xt) / n for j in range(d)]
    sd = [math.sqrt(sum((x[j] - mu[j]) ** 2 for x in Xt) / n) or 1.0 for j in range(d)]

    def scale(X):
        return [[(x[j] - mu[j]) / sd[j] for j in range(d)] for x in X]
    return scale(Xt), scale(Xv)


def run(seed, lr=0.5, epochs=400, l2=0.0, init_scale=0.5, momentum=0.0, standardise_inputs=False,
        n_train=50, n_pool=20000, n_eval=1000, d=30):
    (Xt, Yt), (Xv, Yv) = make_data(seed, n_train, n_pool, d)
    if standardise_inputs:
        Xt, Xv = standardise(Xt, Xv)
    w, b = fit(Xt, Yt, lr, epochs, l2, init_scale, momentum, random.Random(seed * 7919 + 1))
    config = f"{lr}|{epochs}|{l2}|{init_scale}|{momentum}|{standardise_inputs}"
    pick = random.Random(f"eval|{seed}|{config}").sample(range(n_pool), n_eval)
    return accuracy(w, b, [Xv[i] for i in pick], [Yv[i] for i in pick])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=int(os.environ.get("RESEARCH_SEED", 0)))
    p.add_argument("--variant", choices=sorted(VARIANTS), help="candidate change to apply (default: none)")
    a = p.parse_args()
    config = dict(VARIANTS[a.variant]) if a.variant else {}
    if config.pop("standardise", False):
        config["standardise_inputs"] = True
    score = run(a.seed, **config)
    print(f"val_acc={score:.4f}")
    if os.environ.get("RESEARCH_RUN_DIR"):
        with open(os.path.join(os.environ["RESEARCH_RUN_DIR"], "metrics.json"), "w") as f:
            json.dump({"val_acc": score}, f)


if __name__ == "__main__":
    main()
