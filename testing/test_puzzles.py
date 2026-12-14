import unittest
from pathlib import Path

from board import load_puzzle_from_file, is_valid_solution
from solvers import backtracking_search, genetic_algorithm
from solvers.memetic import memetic_algorithm
from testing.test_board import ASSIGNMENT_SOLUTION, bulbs_from_layout

PUZZLE_FOLDER = Path(__file__).resolve().parent.parent / "puzzles"

SIZES = {
    "easy_5x5": (5, 5),
    "medium_7x7": (7, 7),
    "assignment_10x10": (10, 10),
    "hard_10x10": (10, 10),
    "large_14x14": (14, 14),
}


def load(name):
    return load_puzzle_from_file(PUZZLE_FOLDER / f"{name}.txt")


class TestPuzzleFiles(unittest.TestCase):
    def test_dimensions(self):
        for name, (rows, cols) in SIZES.items():
            with self.subTest(puzzle=name):
                board = load(name)
                self.assertEqual((board.rows, board.cols), (rows, cols))

    def test_backtracking_solves_every_puzzle(self):
        for name in SIZES:
            with self.subTest(puzzle=name):
                board = load(name)
                solution = backtracking_search(board)

                self.assertIsNotNone(solution)
                self.assertTrue(is_valid_solution(board, solution))

    def test_memetic_solves_every_puzzle(self):
        for name in SIZES:
            with self.subTest(puzzle=name):
                board = load(name)
                result = memetic_algorithm(board, seed=0)

                self.assertTrue(result.solved)
                self.assertTrue(is_valid_solution(board, result.solution))

    def test_assignment_puzzle_matches_sheet_solution(self):
        board = load("assignment_10x10")
        expected = bulbs_from_layout(ASSIGNMENT_SOLUTION)

        self.assertEqual(backtracking_search(board), expected)
        self.assertEqual(memetic_algorithm(board, seed=0).solution, expected)

    def test_genetic_result_is_always_valid_or_none(self):
        board = load("easy_5x5")
        result = genetic_algorithm(board, population_size=30, generations=200, seed=1)

        if result.solved:
            self.assertTrue(is_valid_solution(board, result.solution))
        else:
            self.assertIsNone(result.solution)


if __name__ == "__main__":
    unittest.main()
