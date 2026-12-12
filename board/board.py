WHITE = "."
BLACK = "#"
BULB = "B"
LIT = "*"

VALID_CELLS = {WHITE, BLACK, "0", "1", "2", "3", "4"}

DIRECTIONS = [
    (-1, 0),
    (1, 0),
    (0, -1),
    (0, 1)
]


def validate_board_format(grid):
    if not isinstance(grid, (list, tuple)) or not grid:
        raise ValueError("Board cannot be empty.")

    if not all(isinstance(row, (list, tuple, str)) for row in grid):
        raise ValueError("Each row must be a list, tuple, or string.")

    cols = len(grid[0])

    if cols == 0:
        raise ValueError("Board rows cannot be empty.")

    for row in grid:
        if len(row) != cols:
            raise ValueError("All rows must have the same length.")

        for cell in row:
            if not isinstance(cell, str) or cell not in VALID_CELLS:
                raise ValueError(f"Invalid cell: {cell}")

    rows = len(grid)

    for r in range(rows):
        for c in range(cols):
            if grid[r][c].isdigit():
                required = int(grid[r][c])

                adjacent_white = sum(
                    1 for nr, nc in (
                        (r - 1, c),
                        (r + 1, c),
                        (r, c - 1),
                        (r, c + 1)
                    )
                    if 0 <= nr < rows
                    and 0 <= nc < cols
                    and grid[nr][nc] == WHITE
                )

                if required > adjacent_white:
                    raise ValueError(
                        f"Impossible numbered cell at ({r}, {c})"
                    )

    return True


class Board:
    def __init__(self, grid):
        validate_board_format(grid)

        self.grid = [list(row) for row in grid]
        self.rows = len(self.grid)
        self.cols = len(self.grid[0])

        self.visible = {
            (r, c): frozenset(self._compute_visible(r, c))
            for r in range(self.rows)
            for c in range(self.cols)
            if self.grid[r][c] == WHITE
        }

    def is_inside(self, row, col):
        return 0 <= row < self.rows and 0 <= col < self.cols

    def get_cell(self, row, col):
        if not self.is_inside(row, col):
            raise IndexError("Position is outside the board.")

        return self.grid[row][col]

    def is_white(self, row, col):
        return self.is_inside(row, col) and self.grid[row][col] == WHITE

    def get_white_cells(self):
        return [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if self.is_white(r, c)
        ]

    def get_numbered_cells(self):
        numbered = []

        for r in range(self.rows):
            for c in range(self.cols):
                cell = self.grid[r][c]

                if cell.isdigit():
                    numbered.append((r, c, int(cell)))

        return numbered

    def get_adjacent_cells(self, row, col):
        neighbors = []

        for dr, dc in DIRECTIONS:
            nr, nc = row + dr, col + dc

            if self.is_inside(nr, nc):
                neighbors.append((nr, nc))

        return neighbors

    def get_adjacent_white_cells(self, row, col):
        return [
            (r, c)
            for r, c in self.get_adjacent_cells(row, col)
            if self.is_white(r, c)
        ]

    def _compute_visible(self, row, col):
        visible = {(row, col)}

        for dr, dc in DIRECTIONS:
            nr, nc = row + dr, col + dc

            while self.is_inside(nr, nc) and self.is_white(nr, nc):
                visible.add((nr, nc))
                nr += dr
                nc += dc

        return visible

    def get_visible_cells(self, row, col):
        if not self.is_white(row, col):
            return set()

        return set(self.visible[(row, col)])

    def add_bulb(self, bulbs, row, col):
        if not self.is_white(row, col):
            return False

        bulbs.add((row, col))
        return True

    def remove_bulb(self, bulbs, row, col):
        if (row, col) not in bulbs:
            return False

        bulbs.remove((row, col))
        return True

    def has_bulb(self, bulbs, row, col):
        return (row, col) in bulbs

    def display(self, bulbs=None, show_lit=False):
        bulbs = bulbs or set()
        lit = set()

        if show_lit:
            for bulb in bulbs:
                if self.is_white(*bulb):
                    lit.update(self.visible[bulb])

        for r in range(self.rows):
            row_display = []

            for c in range(self.cols):
                if (r, c) in bulbs:
                    row_display.append(BULB)
                elif (r, c) in lit:
                    row_display.append(LIT)
                else:
                    row_display.append(self.grid[r][c])

            print(" ".join(row_display))


def bulbs_to_chromosome(board, bulbs):
    bulbs = set(bulbs)

    return [1 if cell in bulbs else 0 for cell in board.get_white_cells()]


def chromosome_to_bulbs(board, chromosome):
    white_cells = board.get_white_cells()

    if len(chromosome) != len(white_cells):
        raise ValueError(
            "Chromosome length must equal the number of white cells."
        )

    return {cell for cell, gene in zip(white_cells, chromosome) if gene}
