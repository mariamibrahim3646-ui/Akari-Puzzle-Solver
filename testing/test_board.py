import contextlib
import io
import os
import tempfile
import unittest

from board import (
    Board,
    is_valid_solution,
    validate_partial_solution,
    is_illuminated,
    has_bulb_conflict,
    check_numbered_cells,
    all_white_cells_illuminated,
    get_lit_cells,
    count_unlit_cells,
    count_bulb_conflicts,
    count_violated_numbers,
    load_puzzle_from_string,
    load_puzzle_from_file,
    SAMPLE_PUZZLES
)

from board.board import bulbs_to_chromosome, chromosome_to_bulbs
from board.validation import evaluate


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

ASSIGNMENT_SOLUTION = """
#B.#B....#
...B...#..
B3B...0..B
.B2..#...1
...10#B...
...B1##B..
#.B.2B.2B.
B..#B...#B
..1.....B.
0.B...1B.0
"""


def bulbs_from_layout(layout):
    lines = [line for line in layout.strip().splitlines() if line.strip()]

    return {
        (r, c)
        for r, line in enumerate(lines)
        for c, ch in enumerate(line.strip())
        if ch == "B"
    }


class TestBoardRepresentation(unittest.TestCase):
    def setUp(self):
        self.board = Board([
            [".", "."],
            [".", "."]
        ])

    def test_board_dimensions(self):
        self.assertEqual(self.board.rows, 2)
        self.assertEqual(self.board.cols, 2)

    def test_white_cell(self):
        self.assertTrue(self.board.is_white(0, 0))

    def test_get_white_cells(self):
        self.assertEqual(len(self.board.get_white_cells()), 4)

    def test_adjacent_cells(self):
        neighbors = self.board.get_adjacent_cells(0, 0)
        self.assertEqual(len(neighbors), 2)

    def test_get_numbered_cells(self):
        board = Board([
            [".", "2", "."],
            ["#", "0", "."]
        ])

        self.assertEqual(
            board.get_numbered_cells(),
            [(0, 1, 2), (1, 1, 0)]
        )

    def test_get_adjacent_white_cells(self):
        board = Board([
            ["#", ".", "#"],
            [".", "1", "."],
            ["#", ".", "#"]
        ])

        self.assertEqual(
            set(board.get_adjacent_white_cells(1, 1)),
            {(0, 1), (1, 0), (1, 2), (2, 1)}
        )

    def test_get_visible_cells(self):
        board = Board([
            [".", ".", "#", "."]
        ])

        self.assertEqual(
            board.get_visible_cells(0, 0),
            {(0, 0), (0, 1)}
        )


class TestAkariValidation(unittest.TestCase):
    def test_valid_solution(self):
        board = Board([
            [".", "."],
            [".", "."]
        ])

        bulbs = {(0, 0), (1, 1)}

        self.assertTrue(is_valid_solution(board, bulbs))

    def test_bulb_conflict(self):
        board = Board([[".", "."]])
        bulbs = {(0, 0), (0, 1)}

        self.assertTrue(has_bulb_conflict(board, bulbs))

    def test_numbered_cell_constraint(self):
        board = Board([[".", "1", "."]])
        bulbs = {(0, 0), (0, 2)}

        self.assertFalse(check_numbered_cells(board, bulbs))

    def test_all_cells_illuminated(self):
        board = Board([
            [".", "."],
            [".", "."]
        ])

        bulbs = {(0, 0), (1, 1)}

        self.assertTrue(all_white_cells_illuminated(board, bulbs))

    def test_partial_solution(self):
        board = Board([
            [".", ".", "."],
            [".", ".", "."]
        ])

        bulbs = {(0, 0)}

        self.assertTrue(validate_partial_solution(board, bulbs))

    def test_invalid_complete_solution(self):
        board = Board([
            [".", "."],
            [".", "."]
        ])

        bulbs = {(0, 0)}

        self.assertFalse(is_valid_solution(board, bulbs))


class TestNewAkariFeatures(unittest.TestCase):
    def test_black_cell_blocks_light(self):
        board = Board([[".", "#", "."]])
        bulbs = {(0, 0)}

        self.assertEqual(count_unlit_cells(board, bulbs), 1)

        self.assertFalse(
            is_illuminated(board, bulbs, 0, 2)
        )

    def test_number_zero(self):
        board = Board([["0", "."]])

        self.assertEqual(
            count_violated_numbers(board, set()),
            0
        )

    def test_number_four(self):
        board = Board([
            [".", ".", "."],
            [".", "4", "."],
            [".", ".", "."]
        ])

        bulbs = {
            (0, 1),
            (2, 1),
            (1, 0),
            (1, 2)
        }

        self.assertEqual(
            count_violated_numbers(board, bulbs),
            0
        )

        self.assertTrue(is_valid_solution(board, bulbs))

    def test_invalid_board_raises_value_error(self):
        with self.assertRaises(ValueError):
            Board([
                [".", "."],
                ["#", ".", "."]
            ])

    def test_invalid_cell_raises_value_error(self):
        with self.assertRaises(ValueError):
            Board([
                [".", "X"]
            ])

    def test_bulb_on_black_cell_is_invalid(self):
        board = Board([[".", "#"]])

        self.assertFalse(
            is_valid_solution(board, {(0, 1)})
        )

    def test_count_bulb_conflict_pairs(self):
        board = Board([[".", ".", "."]])

        bulbs = {
            (0, 0),
            (0, 1),
            (0, 2)
        }

        self.assertEqual(
            count_bulb_conflicts(board, bulbs),
            3
        )

    def test_get_lit_cells(self):
        board = Board([[".", ".", "#", "."]])
        bulbs = {(0, 0)}

        self.assertEqual(
            get_lit_cells(board, bulbs),
            {(0, 0), (0, 1)}
        )

    def test_puzzle_loader_from_string(self):
        board = load_puzzle_from_string(".1.")

        self.assertEqual(board.rows, 1)
        self.assertEqual(board.cols, 3)

        self.assertEqual(
            board.get_numbered_cells(),
            [(0, 1, 1)]
        )

    def test_sample_puzzle_solution(self):
        board = load_puzzle_from_string(
            SAMPLE_PUZZLES["simple_1x1"]
        )

        self.assertTrue(
            is_valid_solution(board, {(0, 0)})
        )


class TestAssignmentPuzzle(unittest.TestCase):
    def setUp(self):
        self.board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)
        self.bulbs = {
            (r, c) for r, c in bulbs_from_layout(ASSIGNMENT_SOLUTION)
        }

    def test_dimensions(self):
        self.assertEqual((self.board.rows, self.board.cols), (10, 10))

    def test_known_solution_is_valid(self):
        self.assertTrue(is_valid_solution(self.board, self.bulbs))
        self.assertTrue(validate_partial_solution(self.board, self.bulbs))
        self.assertEqual(evaluate(self.board, self.bulbs), (0, 0, 0))

    def test_removing_a_bulb_breaks_solution(self):
        broken = set(self.bulbs)
        broken.remove(sorted(broken)[0])

        self.assertFalse(is_valid_solution(self.board, broken))
        self.assertGreater(sum(evaluate(self.board, broken)), 0)

    def test_partial_solutions_of_known_solution_are_accepted(self):
        partial = set(sorted(self.bulbs)[:10])

        self.assertTrue(validate_partial_solution(self.board, partial))
        self.assertTrue(validate_partial_solution(self.board, set()))


class TestEvaluate(unittest.TestCase):
    def test_matches_individual_counters(self):
        board = Board([
            [".", ".", "#", "."],
            [".", "1", ".", "."]
        ])

        for bulbs in [set(), {(0, 0)}, {(0, 0), (1, 0)}, {(0, 0), (1, 3)}]:
            self.assertEqual(
                evaluate(board, bulbs),
                (
                    count_unlit_cells(board, bulbs),
                    count_bulb_conflicts(board, bulbs),
                    count_violated_numbers(board, bulbs),
                )
            )

    def test_ignores_bulbs_on_black_cells(self):
        board = Board([[".", "#"]])

        self.assertEqual(evaluate(board, {(0, 1)}), (1, 0, 0))


class TestStrongerPartialValidation(unittest.TestCase):
    def test_dead_cell_is_rejected(self):
        board = Board([["0", ".", "#"]])

        self.assertFalse(validate_partial_solution(board, set()))

    def test_number_cannot_be_reached_with_lit_neighbors(self):
        board = Board([
            [".", ".", "."],
            [".", "2", "."],
            [".", ".", "."]
        ])

        self.assertTrue(validate_partial_solution(board, {(0, 0)}))
        self.assertFalse(validate_partial_solution(board, {(0, 0), (2, 2)}))

    def test_too_many_bulbs_around_number_rejected(self):
        board = Board([[".", "1", "."]])

        self.assertFalse(validate_partial_solution(board, {(0, 0), (0, 2)}))

    def test_bulb_out_of_bounds_is_invalid(self):
        board = Board([[".", "."]])

        self.assertFalse(is_valid_solution(board, {(5, 5)}))
        self.assertFalse(validate_partial_solution(board, {(5, 5)}))


class TestBoardExtras(unittest.TestCase):
    def test_visibility_cache_matches_get_visible_cells(self):
        board = load_puzzle_from_string(ASSIGNMENT_PUZZLE)

        for cell in board.get_white_cells():
            self.assertEqual(board.visible[cell], board.get_visible_cells(*cell))

        self.assertEqual(board.get_visible_cells(0, 0), set())

    def test_is_illuminated(self):
        board = Board([[".", ".", "#", "."]])

        self.assertTrue(is_illuminated(board, {(0, 0)}, 0, 1))
        self.assertFalse(is_illuminated(board, {(0, 0)}, 0, 3))
        self.assertFalse(is_illuminated(board, {(0, 0)}, 0, 2))

    def test_chromosome_round_trip(self):
        board = Board([
            [".", "#", "."],
            [".", ".", "."]
        ])
        bulbs = {(0, 0), (1, 2)}

        chromosome = bulbs_to_chromosome(board, bulbs)

        self.assertEqual(chromosome, [1, 0, 0, 0, 1])
        self.assertEqual(chromosome_to_bulbs(board, chromosome), bulbs)

    def test_chromosome_wrong_length_raises(self):
        board = Board([[".", "."]])

        with self.assertRaises(ValueError):
            chromosome_to_bulbs(board, [1])

    def test_load_puzzle_with_spaces(self):
        board = load_puzzle_from_string(". . #\n1 . .")

        self.assertEqual((board.rows, board.cols), (2, 3))
        self.assertEqual(board.get_numbered_cells(), [(1, 0, 1)])

    def test_load_puzzle_from_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "puzzle.txt")

            with open(path, "w", encoding="utf-8") as f:
                f.write("..\n.1\n")

            board = load_puzzle_from_file(path)

        self.assertEqual((board.rows, board.cols), (2, 2))

    def test_load_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_puzzle_from_file("does_not_exist.txt")

    def test_display_shows_lit_cells(self):
        board = Board([[".", ".", "#", "."]])
        buffer = io.StringIO()

        with contextlib.redirect_stdout(buffer):
            board.display({(0, 0)}, show_lit=True)

        self.assertEqual(buffer.getvalue().strip(), "B * # .")


if __name__ == "__main__":
    unittest.main()
