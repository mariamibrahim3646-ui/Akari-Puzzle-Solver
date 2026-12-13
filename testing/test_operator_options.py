import random
import unittest

from board import load_puzzle_from_string, is_valid_solution, SAMPLE_PUZZLES
from solvers import (
    backtracking_search,
    genetic_algorithm,
    memetic_algorithm,
    run_backtracking,
    run_genetic,
    run_memetic,
)
from solvers.genetic import (
    roulette_selection,
    rank_selection,
    two_point_crossover,
    swap_mutation,
    select_survivors,
    SELECTIONS,
    CROSSOVERS,
    MUTATIONS,
    SURVIVORS,
)

SMALL = """
.1..
...#
#...
..2.
"""


class TestNewOperators(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(0)

    def test_roulette_prefers_low_penalty(self):
        population = [["good"], ["bad"]]
        penalties = [0, 99]
        picks = [roulette_selection(population, penalties, self.rng)[0]
                 for _ in range(500)]
        self.assertGreater(picks.count("good"), 450)

    def test_rank_selection_prefers_best(self):
        population = [["a"], ["b"], ["c"]]
        penalties = [10, 0, 5]
        picks = [rank_selection(population, penalties, self.rng)[0]
                 for _ in range(3000)]
        self.assertGreater(picks.count("b"), picks.count("c"))
        self.assertGreater(picks.count("c"), picks.count("a"))

    def test_two_point_crossover_keeps_genes(self):
        p1, p2 = [0] * 10, [1] * 10
        c1, c2 = two_point_crossover(p1, p2, self.rng)
        self.assertEqual(len(c1), 10)
        self.assertTrue(all(a + b == 1 for a, b in zip(c1, c2)))
        self.assertEqual(c1[0], 0)
        self.assertIn(1, c1)

    def test_swap_mutation_keeps_bulb_count(self):
        chrom = [1, 0, 0, 1, 0, 1, 0, 0]
        child = swap_mutation(chrom, 1.0, self.rng)
        self.assertEqual(sum(child), sum(chrom))
        self.assertEqual(chrom, [1, 0, 0, 1, 0, 1, 0, 0])

    def test_generational_survivors_keep_elite(self):
        parents = [[0], [1], [2]]
        children = [[7], [8]]
        pop, pen = select_survivors("generational", parents, [5, 1, 9],
                                    children, [50, 60], 3, 1)
        self.assertEqual(pop, [[1], [7], [8]])
        self.assertEqual(pen, [1, 50, 60])

    def test_mu_plus_lambda_keeps_best_of_both(self):
        parents = [[0], [1], [2]]
        children = [[7], [8], [9]]
        pop, pen = select_survivors("mu_plus_lambda", parents, [5, 1, 9],
                                    children, [0, 60, 2], 3, 0)
        self.assertEqual(pen, [0, 1, 2])
        self.assertEqual(pop, [[7], [1], [9]])

    def test_every_option_combination_runs_and_is_honest(self):
        board = load_puzzle_from_string(SMALL)

        for algorithm in (genetic_algorithm, memetic_algorithm):
            for selection in SELECTIONS:
                for crossover in CROSSOVERS:
                    for mutation in MUTATIONS:
                        for survivor in SURVIVORS:
                            with self.subTest(algorithm=algorithm.__name__,
                                              selection=selection, crossover=crossover,
                                              mutation=mutation, survivor=survivor):
                                result = algorithm(
                                    board, population_size=20, generations=60, seed=1,
                                    selection=selection, crossover=crossover,
                                    mutation=mutation, survivor=survivor)
                                if result.solved:
                                    self.assertTrue(is_valid_solution(board, result.solution))
                                self.assertEqual(len(result.avg_history), result.generations + 1)
                                self.assertTrue(all(
                                    b <= a for a, b in zip(result.history, result.history[1:])))

    def test_unknown_option_names(self):
        board = load_puzzle_from_string("..")
        for bad in ({"selection": "x"}, {"mutation": "x"}, {"survivor": "x"},
                    {"crossover": "x"}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    genetic_algorithm(board, **bad)
                with self.assertRaises(ValueError):
                    memetic_algorithm(board, **bad)


class TestCallbackAndStats(unittest.TestCase):
    def test_callback_sees_every_generation(self):
        board = load_puzzle_from_string(SMALL)
        seen = []

        def callback(gen, best, avg, chrom):
            seen.append((gen, best, avg))

        result = genetic_algorithm(board, generations=40, seed=3, on_generation=callback)
        self.assertEqual([g for g, _, _ in seen], list(range(result.generations + 1)))
        self.assertEqual([b for _, b, _ in seen], result.history)

    def test_callback_can_stop_the_search(self):
        board = load_puzzle_from_string("0.#")
        for algorithm in (genetic_algorithm, memetic_algorithm):
            with self.subTest(algorithm=algorithm.__name__):
                result = algorithm(board, generations=500, seed=0,
                                   on_generation=lambda g, *_: g >= 5)
                self.assertTrue(result.stopped)
                self.assertEqual(result.generations, 5)

    def test_backtracking_stats(self):
        board = load_puzzle_from_string(SAMPLE_PUZZLES["number_four"])
        stats = {}
        solution = backtracking_search(board, stats=stats)
        self.assertIsNotNone(solution)
        self.assertGreater(stats["nodes"], 0)
        self.assertFalse(stats["stopped"])

    def test_backtracking_can_be_stopped(self):
        board = load_puzzle_from_string("\n".join(["." * 12] * 12))
        stats = {}
        solution = backtracking_search(board, stats=stats, should_stop=lambda: True)
        if solution is None:
            self.assertTrue(stats["stopped"])

    def test_runner_fills_extra_fields(self):
        board = load_puzzle_from_string(SMALL)
        bt = run_backtracking(board)
        self.assertIsNotNone(bt.nodes)
        ga = run_genetic(board, generations=50, seed=0)
        self.assertEqual(len(ga.avg_history), len(ga.history))
        self.assertIsNotNone(ga.best_bulbs)
        ma = run_memetic(board, generations=50, seed=0)
        self.assertIsNotNone(ma.repairs)


if __name__ == "__main__":
    unittest.main()
