from pathlib import Path

from board import load_puzzle_from_file
from solvers import run_backtracking, run_genetic, run_memetic

PUZZLE_FOLDER = Path(__file__).parent / "puzzles"
DEFAULT_PUZZLE = "assignment_10x10"
PUZZLE_ORDER = ["easy_5x5", "medium_7x7", "assignment_10x10", "hard_10x10", "large_14x14"]

ALGORITHMS = {
    "1": ("Backtracking", run_backtracking),
    "2": ("Genetic", lambda board: run_genetic(board, seed=0)),
    "3": ("Memetic", lambda board: run_memetic(board, seed=0)),
}


def show_result(board, result):
    print(f"\n=== {result.algorithm_name.upper()} ===")
    print("Solved        :", result.solved)
    print("Valid solution:", result.is_valid)
    print("Time (seconds):", round(result.execution_time, 3))

    if result.generations is not None:
        print("Generations   :", result.generations)
        print("Best fitness  :", round(result.best_fitness, 4))
        print("Best penalty  :", result.best_penalty)

    if result.solved:
        board.display(result.solution, show_lit=True)


def choose_puzzle():
    found = {path.stem for path in PUZZLE_FOLDER.glob("*.txt")}
    names = [n for n in PUZZLE_ORDER if n in found] + sorted(found - set(PUZZLE_ORDER))

    print("Puzzles:")
    for number, name in enumerate(names, start=1):
        print(f"  {number} - {name}")

    answer = input(f"Choose puzzle [default {DEFAULT_PUZZLE}]: ").strip()

    if answer.isdigit() and 1 <= int(answer) <= len(names):
        name = names[int(answer) - 1]
    elif answer in names:
        name = answer
    else:
        name = DEFAULT_PUZZLE

    return load_puzzle_from_file(PUZZLE_FOLDER / f"{name}.txt")


def main():
    print("AKARI PUZZLE SOLVER")
    board = choose_puzzle()

    print("\n1 - Backtracking")
    print("2 - Genetic Algorithm")
    print("3 - Memetic Algorithm")
    print("4 - Run all")
    choice = input("Choose algorithm (1/2/3/4) [default 3]: ").strip() or "3"

    if choice in ALGORITHMS:
        _, run = ALGORITHMS[choice]
        show_result(board, run(board))
    elif choice == "4":
        for _, run in ALGORITHMS.values():
            show_result(board, run(board))
    else:
        print("Invalid choice. Please enter 1, 2, 3, or 4.")


if __name__ == "__main__":
    main()
