import random
import unittest

from board import (
    Board,
    load_puzzle_from_string,
    is_valid_solution,
    validate_partial_solution,
    has_bulb_conflict,
    count_violated_numbers,
    SAMPLE_PUZZLES,
)
from board.board import bulbs_to_chromosome
from board.validation import evaluate
from solvers import backtracking_search, GAResult
from solvers.memetic import (
    MAResult,
    memetic_algorithm,
    memetic_search,
    remove_bulbs_next_to_zero,
    resolve_conflicts,
    remove_excess_number_bulbs,
    apply_number_rule,
    apply_single_source_rule,
    deterministic_repair,
    hill_climb,
    local_search,
)
from solvers.genetic import compute_penalty


ASSIGNMENT_PUZZLE = """
#..#.....#
.......#..
.3....0...
..2..#...1
...10#....
....1##...
#...2..2..
...#....#.
..1.......
0.....1..0
"""


class TestCleanUp(unittest.TestCase):
    def test_remove_bulbs_next_to_zero(self):
        board = Board([[".", "0", "."], [".", ".", "."]])
        bulbs = {(0, 0), (0, 2), (1, 1)}

        remove_bulbs_next_to_zero(board, bulbs)

        self.assertEqual(bulbs, set())

    def test_resolve_conflicts(self):
        board = Board([[".", ".", "."]])
        bulbs = {(0, 0), (0, 1), (0, 2)}

        resolve_conflicts(board, bulbs)

        self.assertFalse(has_bulb_conflict(board, bulbs))
        self.assertEqual(len(bulbs), 1)

    def test_resolve_conflicts_removes_worst_offender(self):
        board = Board([
            [".", ".", "#", "."],
            [".", "#", ".", "."],
        ])
        bulbs = {(0, 0), (0, 1), (1, 0)}

        resolve_conflicts(board, bulbs)

        self.assertEqual(bulbs, {(0, 1), (1, 0)})

    def test_remove_excess_number_bulbs(self):
        board = Board([[".", "1", "."]])
        bulbs = {(0, 0), (0, 2)}

        remove_excess_number_bulbs(board, bulbs)

        self.assertEqual(count_violated_numbers(board, bulbs), 0)
        self.assertEqual(len(bulbs), 1)


class TestDeterministicRules(unittest.TestCase):
    def test_four_is_surrounded_instantly(self):
        board = load_puzzle_from_string(SAMPLE_PUZZLES["number_four"])

        repaired = deterministic_repair(board, set())

        self.assertEqual(repaired, {(0, 1), (1, 0), (1, 2), (2, 1)})
        self.assertTrue(is_valid_solution(board, repaired))

    def test_number_rule_places_one_bulb_per_call(self):
        board = Board([[".", "2", "."]])
        bulbs = set()

        self.assertTrue(apply_number_rule(board, bulbs))
        self.assertEqual(len(bulbs), 1)
        self.assertTrue(apply_number_rule(board, bulbs))
        self.assertEqual(bulbs, {(0, 0), (0, 2)})
        self.assertFalse(apply_number_rule(board, bulbs))

    def test_number_rule_ignores_lit_neighbours(self):
        board = Board([
            [".", "#", "#"],
            [".", "1", "."],
        ])
        bulbs = {(0, 0)}

        self.assertTrue(apply_number_rule(board, bulbs))
        self.assertIn((1, 2), bulbs)

    def test_single_source_rule(self):
        board = Board([
            [".", "#"],
            [".", "0"],
        ])
        bulbs = set()

        self.assertTrue(apply_single_source_rule(board, bulbs))
        self.assertEqual(bulbs, {(0, 0)})

    def test_repair_does_not_modify_input(self):
        board = Board([[".", ".", "."]])
        bulbs = {(0, 0), (0, 1)}

        deterministic_repair(board, bulbs)

        self.assertEqual(bulbs, {(0, 0), (0, 1)})

    def test_repair_never_creates_conflicts_or_extra_bulbs(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)
        rng = random.Random(1)
        cells = board.get_white_cells()

        for _ in range(30):
            bulbs = {c for c in cells if rng.random() < 0.4}
            repaired = deterministic_repair(board, bulbs)

            self.assertFalse(has_bulb_conflict(board, repaired))

            for row, col, required in board.get_numbered_cells():
                around = sum(
                    1 for c in board.get_adjacent_white_cells(row, col)
                    if c in repaired
                )
                self.assertLessEqual(around, required)

    def test_logic_from_empty_board_is_safe(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        repaired = deterministic_repair(board, set())

        self.assertGreater(len(repaired), 0)
        self.assertTrue(validate_partial_solution(board, repaired))


class TestLocalSearch(unittest.TestCase):
    def test_hill_climb_never_gets_worse(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)
        rng = random.Random(0)
        chrom = [rng.randint(0, 1) for _ in board.get_white_cells()]

        before = compute_penalty(board, chrom)
        after_chrom, after = hill_climb(board, chrom, rng=random.Random(0))

        self.assertLessEqual(after, before)
        self.assertEqual(after, compute_penalty(board, after_chrom))

    def test_local_search_improves_broken_chromosome(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)
        broken = [1] * len(board.get_white_cells())

        new_chrom, penalty = local_search(board, broken)

        self.assertLess(penalty, compute_penalty(board, broken))
        self.assertEqual(penalty, compute_penalty(board, new_chrom))

    def test_local_search_with_hill_climbing(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)
        chrom = [0] * len(board.get_white_cells())

        _, plain = local_search(board, chrom, use_hill_climbing=False)
        _, climbed = local_search(board, chrom, use_hill_climbing=True,
                                  rng=random.Random(0))

        self.assertLessEqual(climbed, plain)

    def test_solved_chromosome_stays_solved(self):
        board = load_puzzle_from_string(SAMPLE_PUZZLES["number_four"])
        chrom = bulbs_to_chromosome(board, {(0, 1), (1, 0), (1, 2), (2, 1)})

        new_chrom, penalty = local_search(board, chrom)

        self.assertEqual(penalty, 0)
        self.assertEqual(new_chrom, chrom)


class TestMemeticAlgorithm(unittest.TestCase):
    def test_result_type(self):
        board = load_puzzle_from_string("..")
        result = memetic_algorithm(board, seed=0)

        self.assertIsInstance(result, MAResult)
        self.assertIsInstance(result, GAResult)

    def test_solves_sample_puzzles(self):
        for name, text in SAMPLE_PUZZLES.items():
            with self.subTest(puzzle=name):
                board = load_puzzle_from_string(text)
                result = memetic_algorithm(board, seed=1)

                self.assertTrue(result.solved)
                self.assertTrue(is_valid_solution(board, result.solution))
                self.assertEqual(result.best_fitness, 1.0)

    def test_solves_assignment_puzzle(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        result = memetic_algorithm(board, seed=0)

        self.assertTrue(result.solved)
        self.assertTrue(is_valid_solution(board, result.solution))
        self.assertEqual(evaluate(board, result.solution), (0, 0, 0))
        self.assertGreater(result.repairs, 0)

    def test_agrees_with_backtracking(self):
        puzzles = [
            ".1..\n...#\n#...\n..2.",
            "..1.\n.#..\n....",
            "..1.\n.#..\n...0",
            "0.#",
        ]

        for text in puzzles:
            with self.subTest(puzzle=text):
                board = load_puzzle_from_string(text)
                expected = backtracking_search(board)
                found = memetic_search(board, generations=100, seed=0)

                if expected is None:
                    self.assertIsNone(found)
                else:
                    self.assertIsNotNone(found)
                    self.assertTrue(is_valid_solution(board, found))

    def test_board_without_white_cells(self):
        board = load_puzzle_from_string("#0")

        result = memetic_algorithm(board, seed=0)

        self.assertEqual(result.solution, set())
        self.assertEqual(result.generations, 0)

    def test_same_seed_same_result(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        r1 = memetic_algorithm(board, generations=5, seed=3)
        r2 = memetic_algorithm(board, generations=5, seed=3)

        self.assertEqual(r1.best_bulbs, r2.best_bulbs)
        self.assertEqual(r1.history, r2.history)

    def test_history_never_gets_worse(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        result = memetic_algorithm(board, generations=20, seed=2)

        self.assertEqual(len(result.history), result.generations + 1)
        self.assertTrue(all(
            later <= earlier
            for earlier, later in zip(result.history, result.history[1:])
        ))

    def test_local_search_rate_zero_is_plain_ga(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        result = memetic_algorithm(board, generations=5,
                                   local_search_rate=0.0, seed=0)

        self.assertEqual(result.repairs, 0)

    def test_invalid_crossover_name(self):
        with self.assertRaises(ValueError):
            memetic_algorithm(load_puzzle_from_string(".."), crossover="x")


if __name__ == "__main__":
    unittest.main()
