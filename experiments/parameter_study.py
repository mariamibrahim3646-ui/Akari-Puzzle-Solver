import csv
from pathlib import Path

from board import load_puzzle_from_file
from solvers import run_genetic, run_memetic

PROJECT = Path(__file__).resolve().parent.parent
OUTPUT = Path(__file__).resolve().parent / "parameter_study"
SEEDS = range(10)

PUZZLE = {"Genetic": "medium_7x7", "Memetic": "assignment_10x10"}

BASELINE = {
    "population_size": 50,
    "generations": 300,
    "crossover_rate": 0.9,
    "mutation_rate": 0.02,
    "tournament_size": 3,
    "elite_size": 2,
    "bulb_probability": 0.2,
    "stagnation_limit": 20,
    "immigrant_ratio": 0.3,
    "selection": "tournament",
    "crossover": "uniform",
    "mutation": "bit_flip",
    "survivor": "generational",
}

BOTH = ("Genetic", "Memetic")
FACTORS = {
    "selection": [(s, {"selection": s}, BOTH) for s in ("tournament", "roulette", "rank")],
    "crossover": [(c, {"crossover": c}, BOTH) for c in ("uniform", "single_point", "two_point")],
    "mutation": [(m, {"mutation": m}, BOTH) for m in ("bit_flip", "swap")],
    "mutation_rate": [(str(r), {"mutation_rate": r}, BOTH) for r in (0.01, 0.02, 0.05, 0.1)],
    "population_size": [(str(p), {"population_size": p}, BOTH) for p in (20, 50, 100)],
    "survivors": [
        ("generational, no elitism", {"survivor": "generational", "elite_size": 0}, BOTH),
        ("generational + elitism(2)", {"survivor": "generational", "elite_size": 2}, BOTH),
        ("mu + lambda", {"survivor": "mu_plus_lambda"}, BOTH),
    ],
    "local_search": [
        ("no local search (rate 0)", {"local_search_rate": 0.0}, ("Memetic",)),
        ("rate 0.5", {"local_search_rate": 0.5}, ("Memetic",)),
        ("rate 1.0 (default)", {"local_search_rate": 1.0}, ("Memetic",)),
    ],
}

FIELDS = ["factor", "option", "algorithm", "puzzle", "runs", "success_rate",
          "avg_best_penalty", "avg_generations", "avg_time"]


def run_factor(factor, boards):
    rows, curves = [], {}

    for label, changes, algorithms in FACTORS[factor]:
        for algorithm in algorithms:
            run = run_genetic if algorithm == "Genetic" else run_memetic
            params = {**BASELINE, **changes}
            results = [run(boards[algorithm], seed=s, **params) for s in SEEDS]

            n = len(results)
            rows.append({
                "factor": factor,
                "option": label,
                "algorithm": algorithm,
                "puzzle": PUZZLE[algorithm],
                "runs": n,
                "success_rate": round(sum(r.solved for r in results) / n, 3),
                "avg_best_penalty": round(sum(r.best_penalty for r in results) / n, 3),
                "avg_generations": round(sum(r.generations for r in results) / n, 1),
                "avg_time": round(sum(r.execution_time for r in results) / n, 4),
            })
            curves[(label, algorithm)] = mean_curve([r.history for r in results])
            print(f"  {factor:16} {label:28} {algorithm:8} "
                  f"success {rows[-1]['success_rate']:.2f}  "
                  f"avg penalty {rows[-1]['avg_best_penalty']}")

    return rows, curves


def mean_curve(histories):
    longest = max(len(h) for h in histories)
    padded = [h + [h[-1]] * (longest - len(h)) for h in histories]
    return [sum(col) / len(col) for col in zip(*padded)]


def plot_factor(factor, rows, curves, plt):
    algorithms = [a for a in BOTH if any(r["algorithm"] == a for r in rows)]
    fig, axes = plt.subplots(1, 1 + len(algorithms), figsize=(5 + 4.5 * len(algorithms), 4.2))
    labels = [label for label, _, _ in FACTORS[factor]]

    ax = axes[0]
    width = 0.8 / len(algorithms)
    for k, algorithm in enumerate(algorithms):
        values = [next((r["success_rate"] for r in rows
                        if r["option"] == lab and r["algorithm"] == algorithm), 0)
                  for lab in labels]
        ax.bar([i + k * width for i in range(len(labels))], values, width,
               label=f"{algorithm} ({PUZZLE[algorithm]})")
    ax.set_xticks([i + width * (len(algorithms) - 1) / 2 for i in range(len(labels))])
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("success rate")
    ax.set_title(f"{factor}: success rate ({len(SEEDS)} seeds)")
    ax.legend(fontsize=8)

    for ax, algorithm in zip(axes[1:], algorithms):
        for lab in labels:
            if (lab, algorithm) in curves:
                ax.plot(curves[(lab, algorithm)], label=lab)
        ax.set_title(f"{algorithm}: average best penalty")
        ax.set_xlabel("generation")
        ax.set_ylabel("best penalty")
        ax.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(OUTPUT / f"{factor}.png", dpi=130)
    plt.close(fig)


def main():
    OUTPUT.mkdir(exist_ok=True)
    boards = {a: load_puzzle_from_file(PROJECT / "puzzles" / f"{p}.txt") for a, p in PUZZLE.items()}

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        plt = None
        print("matplotlib is not installed: graphs will be skipped (pip install matplotlib).")

    all_rows = []
    for factor in FACTORS:
        print(f"Factor: {factor}")
        rows, curves = run_factor(factor, boards)
        all_rows += rows
        if plt is not None:
            plot_factor(factor, rows, curves, plt)

    with open(OUTPUT / "parameter_study.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)

    print("\nSaved parameter_study.csv and graphs in", OUTPUT)


if __name__ == "__main__":
    main()
