import unittest

from board import load_puzzle_from_string, is_valid_solution
from solvers import backtracking_search


class TestBacktracking(unittest.TestCase):
    def test_one_white_cell(self):
        board = load_puzzle_from_string(".")

        solution = backtracking_search(board)

        self.assertEqual(solution, {(0, 0)})
        self.assertTrue(is_valid_solution(board, solution))

    def test_two_by_two_board(self):
        board = load_puzzle_from_string("..\n..")

        solution = backtracking_search(board)

        self.assertIsNotNone(solution)
        self.assertTrue(is_valid_solution(board, solution))

    def test_puzzle_without_solution(self):
        board = load_puzzle_from_string("0.")

        solution = backtracking_search(board)

        self.assertIsNone(solution)

    def test_number_four(self):
        board = load_puzzle_from_string("...\n.4.\n...")

        solution = backtracking_search(board)

        self.assertEqual(solution, {(0, 1), (1, 0), (1, 2), (2, 1)})

    def test_zero_blocks_neighbours(self):
        board = load_puzzle_from_string("...\n.0.\n...")

        solution = backtracking_search(board)

        self.assertIsNotNone(solution)
        self.assertTrue(is_valid_solution(board, solution))

        for neighbour in [(0, 1), (1, 0), (1, 2), (2, 1)]:
            self.assertNotIn(neighbour, solution)

    def test_agrees_with_brute_force_on_small_boards(self):
        puzzles = [".1.\n...\n.2.", "..#\n.1.\n#..", "2.\n.#", ".#.\n...\n.#."]

        for text in puzzles:
            with self.subTest(puzzle=text):
                board = load_puzzle_from_string(text)
                cells = board.get_white_cells()
                exists = any(
                    is_valid_solution(
                        board, {c for i, c in enumerate(cells) if mask >> i & 1}
                    )
                    for mask in range(1 << len(cells))
                )

                solution = backtracking_search(board)

                self.assertEqual(solution is not None, exists)


if __name__ == "__main__":
    unittest.main()
