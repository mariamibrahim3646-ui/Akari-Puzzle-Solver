from pathlib import Path

from .board import Board


def load_puzzle_from_string(puzzle_text):
    if not isinstance(puzzle_text, str):
        raise ValueError("Puzzle must be provided as text.")

    lines = [
        line.strip()
        for line in puzzle_text.strip().splitlines()
        if line.strip()
    ]


    if not lines:
        raise ValueError("Puzzle text cannot be empty.")

    grid = []

    for line in lines:
        if any(char.isspace() for char in line):
            row = line.split()
        else:
            row = list(line)

        grid.append(row)

    return Board(grid)


def load_puzzle_from_file(file_path):
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"Puzzle file not found: {path}")

    puzzle_text = path.read_text(encoding="utf-8")

    return load_puzzle_from_string(puzzle_text)


SAMPLE_PUZZLES = {
    "simple_1x1": """
.
""",

    "simple_2x2": """
..
..
""",

    "number_four": """
...
.4.
...
""",

    "small_with_wall": """
.#.
...
"""
}
