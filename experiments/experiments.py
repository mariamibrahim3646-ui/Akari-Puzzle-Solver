import csv
from pathlib import Path

from board import load_puzzle_from_file
from solvers import run_backtracking, run_genetic, run_memetic

PROJECT = Path(__file__).resolve().parent.parent
OUTPUT = Path(__file__).resolve().parent

PUZZLES = [
    "easy_5x5",
    "medium_7x7",
    "assignment_10x10",
    "hard_10x10",
    "large_14x14",
]
SEEDS = range(30)

COMMON_PARAMS = {
    "population_size": 50,
    "generations": 500,
    "crossover_rate": 0.9,
    "mutation_rate": 0.02,
    "tournament_size": 3,
    "elite_size": 2,
    "bulb_probability": 0.2,
    "stagnation_limit": 20,
    "immigrant_ratio": 0.3,
}

FIELDS = [
    "puzzle", "algorithm", "seed", "solved", "is_valid",
    "time", "generations", "best_fitness", "best_penalty",
]


def run_all():
    rows = []
    histories = {}

    for name in PUZZLES:
        board = load_puzzle_from_file(PROJECT / "puzzles" / f"{name}.txt")
        print(f"Puzzle {name} ...")

        result = run_backtracking(board)
        rows.append(make_row(name, result, seed=""))

        for algorithm, run in (("Genetic", run_genetic), ("Memetic", run_memetic)):
            histories[(name, algorithm)] = []

            for seed in SEEDS:
                result = run(board, seed=seed, **COMMON_PARAMS)
                rows.append(make_row(name, result, seed))
                histories[(name, algorithm)].append((result.history, result.avg_history))

    return rows, histories


def make_row(puzzle, result, seed):
    return {
        "puzzle": puzzle,
        "algorithm": result.algorithm_name,
        "seed": seed,
        "solved": int(result.solved),
        "is_valid": int(result.is_valid),
        "time": round(result.execution_time, 4),
        "generations": "" if result.generations is None else result.generations,
        "best_fitness": "" if result.best_fitness is None else round(result.best_fitness, 4),
        "best_penalty": "" if result.best_penalty is None else result.best_penalty,
    }


def average(values):
    return sum(values) / len(values) if values else None


def summarize(rows):
    summary = []

    for puzzle in PUZZLES:
        for algorithm in ("Backtracking", "Genetic", "Memetic"):
            group = [r for r in rows
                     if r["puzzle"] == puzzle and r["algorithm"] == algorithm]
            fitness = [r["best_fitness"] for r in group if r["best_fitness"] != ""]
            gens = [r["generations"] for r in group if r["generations"] != ""]

            summary.append({
                "puzzle": puzzle,
                "algorithm": algorithm,
                "runs": len(group),
                "success_rate": round(average([r["solved"] for r in group]), 3),
                "avg_time": round(average([r["time"] for r in group]), 4),
                "avg_generations": round(average(gens), 1) if gens else "",
                "best_fitness": max(fitness) if fitness else "",
                "avg_fitness": round(average(fitness), 4) if fitness else "",
            })

    return summary


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def print_summary(summary):
    print(f"\n{'puzzle':18}{'algorithm':14}{'success':>8}{'time(s)':>10}{'gens':>8}{'avg fit':>9}")

    for r in summary:
        print(f"{r['puzzle']:18}{r['algorithm']:14}{r['success_rate']:>8}"
              f"{r['avg_time']:>10}{str(r['avg_generations']):>8}{str(r['avg_fitness']):>9}")


def draw_graphs(summary, histories):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib is not installed: graphs were skipped "
              "(pip install matplotlib).")
        return

    algorithms = ["Backtracking", "Genetic", "Memetic"]
    x = range(len(PUZZLES))
    width = 0.27

    def bar_chart(key, title, ylabel, filename, log=False):
        plt.figure(figsize=(9, 4.5))

        for i, algorithm in enumerate(algorithms):
            values = [next(r[key] for r in summary
                           if r["puzzle"] == p and r["algorithm"] == algorithm)
                      for p in PUZZLES]
            plt.bar([v + i * width for v in x], values, width, label=algorithm)

        plt.xticks([v + width for v in x], PUZZLES, rotation=15)
        plt.title(title)
        plt.ylabel(ylabel)
        if log:
            plt.yscale("log")
        plt.legend()
        plt.tight_layout()
        plt.savefig(OUTPUT / filename, dpi=150)
        plt.close()

    bar_chart("success_rate", "Success rate (30 runs for GA / MA)",
              "success rate", "success_rate.png")
    bar_chart("avg_time", "Average execution time",
              "seconds (log scale)", "execution_time.png", log=True)

    def mean_curve(curves):
        longest = max(len(h) for h in curves)
        padded = [h + [h[-1]] * (longest - len(h)) for h in curves]
        return [sum(col) / len(col) for col in zip(*padded)]

    plt.figure(figsize=(8, 4.5))

    for algorithm in ("Genetic", "Memetic"):
        runs = histories[("assignment_10x10", algorithm)]
        plt.plot(mean_curve([best for best, _ in runs]), label=algorithm)

    plt.title("Convergence on the assignment puzzle (average of 30 runs)")
    plt.xlabel("generation")
    plt.ylabel("best penalty")
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUTPUT / "convergence.png", dpi=150)
    plt.close()

    for algorithm, filename in (("Genetic", "ga_performance.png"),
                                ("Memetic", "ma_performance.png")):
        fig, axes = plt.subplots(1, len(PUZZLES), figsize=(4 * len(PUZZLES), 3.6))

        for ax, puzzle in zip(axes, PUZZLES):
            runs = histories[(puzzle, algorithm)]
            best = mean_curve([b for b, _ in runs])
            avg = mean_curve([a for _, a in runs])
            marker = "o" if len(best) <= 3 else None
            ax.plot(best, marker=marker, label="best penalty")
            ax.plot(avg, "--", marker=marker, label="average penalty")
            if len(best) == 1:
                ax.text(0.5, 0.5, "solved in generation 0\n(initial population\nafter local search)",
                        transform=ax.transAxes, ha="center", fontsize=8)
                ax.set_xticks([0])
            ax.set_title(puzzle, fontsize=10)
            ax.set_xlabel("generation")
            ax.set_ylim(bottom=0)

        axes[0].set_ylabel("penalty (mean of 30 runs)")
        axes[0].legend(fontsize=8)
        fig.suptitle(f"{algorithm} algorithm: performance across the generations")
        fig.tight_layout()
        fig.savefig(OUTPUT / filename, dpi=130)
        plt.close(fig)


def main():
    rows, histories = run_all()
    summary = summarize(rows)

    write_csv(OUTPUT / "results.csv", rows, FIELDS)
    write_csv(OUTPUT / "summary.csv", summary, list(summary[0].keys()))
    print_summary(summary)
    draw_graphs(summary, histories)
    print("\nSaved results.csv, summary.csv and graphs in", OUTPUT)


if __name__ == "__main__":
    main()
