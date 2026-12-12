import random
import unittest

from board import (
    Board,
    load_puzzle_from_string,
    is_valid_solution,
    count_unlit_cells,
    count_bulb_conflicts,
    count_violated_numbers,
    SAMPLE_PUZZLES,
)
from board.board import bulbs_to_chromosome
from solvers.genetic import (
    DEFAULT_WEIGHTS,
    GAResult,
    genetic_algorithm,
    genetic_search,
    compute_penalty,
    fitness,
    random_chromosome,
    tournament_selection,
    uniform_crossover,
    single_point_crossover,
    bit_flip_mutation,
)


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


class TestFitness(unittest.TestCase):
    def setUp(self):
        self.board = Board([
            [".", ".", "#", "."],
            [".", "1", ".", "."]
        ])

    def test_penalty_matches_individual_counters(self):
        for bulbs in [set(), {(0, 0)}, {(0, 0), (1, 0)}, {(0, 0), (1, 3)}]:
            chromosome = bulbs_to_chromosome(self.board, bulbs)

            expected = (
                DEFAULT_WEIGHTS["unlit"] * count_unlit_cells(self.board, bulbs)
                + DEFAULT_WEIGHTS["conflict"] * count_bulb_conflicts(self.board, bulbs)
                + DEFAULT_WEIGHTS["number"] * count_violated_numbers(self.board, bulbs)
            )

            self.assertEqual(compute_penalty(self.board, chromosome), expected)

    def test_valid_solution_has_perfect_fitness(self):
        board = Board([[".", "."], [".", "."]])
        chromosome = bulbs_to_chromosome(board, {(0, 0), (1, 1)})

        self.assertEqual(compute_penalty(board, chromosome), 0)
        self.assertEqual(fitness(board, chromosome), 1.0)

    def test_fitness_penalises_each_rule(self):
        board = Board([[".", "1", "."]])

        unlit = bulbs_to_chromosome(board, set())
        conflict = bulbs_to_chromosome(board, {(0, 0), (0, 2)})

        self.assertLess(fitness(board, unlit), 1.0)
        self.assertLess(fitness(board, conflict), 1.0)

        line = Board([[".", ".", "."]])
        two_bulbs = bulbs_to_chromosome(line, {(0, 0), (0, 2)})

        self.assertLess(fitness(line, two_bulbs), 1.0)

    def test_custom_weights(self):
        board = Board([[".", "."]])
        chromosome = [0, 0]
        weights = {"unlit": 5, "conflict": 1, "number": 1}

        self.assertEqual(compute_penalty(board, chromosome, weights), 10)


class TestOperators(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(0)

    def test_random_chromosome(self):
        chrom = random_chromosome(50, 0.3, self.rng)

        self.assertEqual(len(chrom), 50)
        self.assertTrue(set(chrom) <= {0, 1})
        self.assertEqual(random_chromosome(10, 0.0, self.rng), [0] * 10)
        self.assertEqual(random_chromosome(10, 1.0, self.rng), [1] * 10)

    def test_tournament_picks_best_when_all_compete(self):
        population = [[0], [1], [0]]
        penalties = [5, 1, 3]

        winner = tournament_selection(population, penalties, 3, self.rng)

        self.assertEqual(winner, [1])

    def test_uniform_crossover_keeps_genes(self):
        p1, p2 = [0] * 10, [1] * 10
        c1, c2 = uniform_crossover(p1, p2, self.rng)

        self.assertEqual(len(c1), 10)
        self.assertTrue(all(a + b == 1 for a, b in zip(c1, c2)))

    def test_single_point_crossover(self):
        p1, p2 = [0] * 6, [1] * 6
        c1, c2 = single_point_crossover(p1, p2, self.rng)

        self.assertEqual(len(c1), 6)
        self.assertEqual(c1[0], 0)
        self.assertEqual(c1[-1], 1)
        self.assertTrue(all(a + b == 1 for a, b in zip(c1, c2)))

    def test_mutation(self):
        chrom = [0, 1, 0, 1]

        self.assertEqual(bit_flip_mutation(chrom, 0.0, self.rng), chrom)
        self.assertEqual(bit_flip_mutation(chrom, 1.0, self.rng), [1, 0, 1, 0])
        self.assertEqual(chrom, [0, 1, 0, 1])


class TestGeneticAlgorithm(unittest.TestCase):
    def test_solves_sample_puzzles(self):
        for name, text in SAMPLE_PUZZLES.items():
            with self.subTest(puzzle=name):
                board = load_puzzle_from_string(text)
                result = genetic_algorithm(board, generations=300, seed=1)

                self.assertTrue(result.solved)
                self.assertTrue(is_valid_solution(board, result.solution))
                self.assertEqual(result.best_scores, (0, 0, 0))
                self.assertEqual(result.best_fitness, 1.0)

    def test_number_four_is_surrounded(self):
        board = load_puzzle_from_string(SAMPLE_PUZZLES["number_four"])

        solution = genetic_search(board, generations=300, seed=3)

        self.assertEqual(solution, {(0, 1), (1, 0), (1, 2), (2, 1)})

    def test_small_puzzle_with_numbers(self):
        board = load_puzzle_from_string("""
.1..
...#
#...
..2.
""")
        result = genetic_algorithm(board, generations=500, seed=7)

        self.assertTrue(result.solved)
        self.assertTrue(is_valid_solution(board, result.solution))

    def test_agrees_with_backtracking_on_unsolvable_puzzle(self):
        from solvers import backtracking_search

        board = load_puzzle_from_string("..1.\n.#..\n...0")

        self.assertIsNone(backtracking_search(board))
        self.assertIsNone(genetic_search(board, generations=100, seed=0))

    def test_unsolvable_puzzle_returns_none(self):
        board = load_puzzle_from_string("0.#")

        result = genetic_algorithm(board, population_size=20,
                                   generations=50, seed=0)

        self.assertFalse(result.solved)
        self.assertIsNone(result.solution)
        self.assertGreater(result.best_penalty, 0)

    def test_board_without_white_cells(self):
        board = load_puzzle_from_string("#0")

        result = genetic_algorithm(board, seed=0)

        self.assertEqual(result.solution, set())
        self.assertEqual(result.generations, 0)

    def test_same_seed_same_result(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        r1 = genetic_algorithm(board, generations=30, seed=42)
        r2 = genetic_algorithm(board, generations=30, seed=42)

        self.assertEqual(r1.best_bulbs, r2.best_bulbs)
        self.assertEqual(r1.history, r2.history)

    def test_history_never_gets_worse(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        result = genetic_algorithm(board, generations=100, seed=5)

        self.assertIsInstance(result, GAResult)
        self.assertEqual(len(result.history), result.generations + 1)
        self.assertTrue(all(
            later <= earlier
            for earlier, later in zip(result.history, result.history[1:])
        ))
        self.assertLess(result.history[-1], result.history[0])

    def test_assignment_puzzle_result_is_consistent(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        result = genetic_algorithm(board, generations=150, seed=0)

        if result.solved:
            self.assertTrue(is_valid_solution(board, result.solution))
        else:
            self.assertFalse(is_valid_solution(board, result.best_bulbs))
            self.assertGreater(sum(result.best_scores), 0)

    def test_invalid_crossover_name(self):
        board = load_puzzle_from_string("..")

        with self.assertRaises(ValueError):
            genetic_algorithm(board, crossover="unknown")

    def test_single_point_crossover_option(self):
        board = load_puzzle_from_string(SAMPLE_PUZZLES["small_with_wall"])

        result = genetic_algorithm(board, crossover="single_point",
                                   generations=300, seed=2)

        self.assertTrue(result.solved)


if __name__ == "__main__":
    unittest.main()
