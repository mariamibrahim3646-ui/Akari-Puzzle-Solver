import random

from .board import WHITE, BLACK, DIRECTIONS


def generate_puzzle(rows, cols, black_ratio=0.2, number_ratio=0.6, seed=None):
    rng = random.Random(seed)
    grid = [[BLACK if rng.random() < black_ratio else WHITE for _ in range(cols)]
            for _ in range(rows)]

    def inside(r, c):
        return 0 <= r < rows and 0 <= c < cols

    def seen_from(r, c):
        cells = {(r, c)}
        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            while inside(nr, nc) and grid[nr][nc] == WHITE:
                cells.add((nr, nc))
                nr += dr
                nc += dc
        return cells

    whites = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] == WHITE]
    rng.shuffle(whites)

    bulbs, lit = set(), set()
    for cell in whites:
        if cell not in lit:
            bulbs.add(cell)
            lit |= seen_from(*cell)

    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == BLACK and rng.random() < number_ratio:
                count = sum((r + dr, c + dc) in bulbs for dr, dc in DIRECTIONS)
                grid[r][c] = str(count)

    return grid, bulbs
