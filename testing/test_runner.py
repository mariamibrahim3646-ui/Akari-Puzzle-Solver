import unittest

from board import Board, load_puzzle_from_string, is_valid_solution
from solvers import run_backtracking, run_genetic, run_memetic, SolverResult

SMALL = """
.....
0#...
.....
.....
.1...
"""

UNSOLVABLE = "0."


class TestRunner(unittest.TestCase):
    def setUp(self):
        self.board = load_puzzle_from_string(SMALL)

    def check_result(self, result, name):
        self.assertIsInstance(result, SolverResult)
        self.assertEqual(result.algorithm_name, name)
        self.assertGreaterEqual(result.execution_time, 0)

    def test_backtracking_wrapper(self):
        result = run_backtracking(self.board)

        self.check_result(result, "Backtracking")
        self.assertTrue(result.solved)
        self.assertTrue(result.is_valid)
        self.assertTrue(is_valid_solution(self.board, result.solution))
        self.assertIsNone(result.generations)
        self.assertIsNone(result.best_fitness)

    def test_genetic_wrapper_keeps_extra_information(self):
        result = run_genetic(self.board, seed=0, generations=200)

        self.check_result(result, "Genetic")
        self.assertIsNotNone(result.generations)
        self.assertGreater(result.best_fitness, 0)
        self.assertEqual(result.solved, result.is_valid)

    def test_memetic_wrapper_keeps_extra_information(self):
        result = run_memetic(self.board, seed=0)

        self.check_result(result, "Memetic")
        self.assertTrue(result.solved)
        self.assertTrue(result.is_valid)
        self.assertEqual(result.best_fitness, 1.0)

    def test_all_algorithms_agree_on_unsolvable_puzzle(self):
        board = load_puzzle_from_string(UNSOLVABLE)

        for result in (
            run_backtracking(board),
            run_genetic(board, seed=0, generations=30),
            run_memetic(board, seed=0, generations=30),
        ):
            with self.subTest(algorithm=result.algorithm_name):
                self.assertFalse(result.solved)
                self.assertFalse(result.is_valid)
                self.assertIsNone(result.solution)


class TestBoardBulbMethods(unittest.TestCase):
    def setUp(self):
        self.board = Board([[".", "#"], [".", "."]])

    def test_add_bulb_on_white_cell(self):
        bulbs = set()

        self.assertTrue(self.board.add_bulb(bulbs, 0, 0))
        self.assertTrue(self.board.has_bulb(bulbs, 0, 0))

    def test_add_bulb_on_black_cell_is_rejected(self):
        bulbs = set()

        self.assertFalse(self.board.add_bulb(bulbs, 0, 1))
        self.assertEqual(bulbs, set())

    def test_remove_bulb(self):
        bulbs = {(1, 1)}

        self.assertTrue(self.board.remove_bulb(bulbs, 1, 1))
        self.assertFalse(self.board.remove_bulb(bulbs, 1, 1))
        self.assertFalse(self.board.has_bulb(bulbs, 1, 1))


if __name__ == "__main__":
    unittest.main()
