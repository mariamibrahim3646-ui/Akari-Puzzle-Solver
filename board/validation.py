from .board import DIRECTIONS


def get_lit_cells(board, bulbs):
    lit_cells = set()

    for row, col in bulbs:
        if board.is_white(row, col):
            lit_cells.update(board.visible[(row, col)])

    return lit_cells


def is_illuminated(board, bulbs, row, col):
    if not board.is_white(row, col):
        return False

    return any(
        bulb in board.visible[(row, col)]
        for bulb in bulbs
        if board.is_white(*bulb)
    )


def count_unlit_cells(board, bulbs):
    lit_cells = get_lit_cells(board, bulbs)

    return sum(
        1 for cell in board.get_white_cells()
        if cell not in lit_cells
    )


def count_bulb_conflicts(board, bulbs):
    bulbs = set(bulbs)
    conflicts = set()

    for bulb in bulbs:
        if not board.is_white(*bulb):
            continue

        visible_cells = board.visible[bulb]

        for other_bulb in visible_cells:
            if other_bulb != bulb and other_bulb in bulbs:
                pair = tuple(sorted((bulb, other_bulb)))
                conflicts.add(pair)

    return len(conflicts)


def evaluate(board, bulbs):
    bulbs = {b for b in bulbs if board.is_white(*b)}

    lit = set()
    conflicts = 0

    for bulb in bulbs:
        visible = board.visible[bulb]
        lit.update(visible)
        conflicts += sum(1 for cell in visible if cell != bulb and cell in bulbs)

    unlit = len(board.visible) - len(lit)
    violations = count_violated_numbers(board, bulbs)

    return unlit, conflicts // 2, violations


def has_bulb_conflict(board, bulbs):
    return count_bulb_conflicts(board, bulbs) > 0


def count_violated_numbers(board, bulbs):
    bulbs = set(bulbs)
    violations = 0

    for row, col, required in board.get_numbered_cells():
        adjacent_bulbs = sum(
            1
            for cell in board.get_adjacent_white_cells(row, col)
            if cell in bulbs
        )

        if adjacent_bulbs != required:
            violations += 1

    return violations


def check_numbered_cells(board, bulbs):
    return count_violated_numbers(board, bulbs) == 0


def all_white_cells_illuminated(board, bulbs):
    return count_unlit_cells(board, bulbs) == 0


def is_valid_solution(board, bulbs):
    bulbs = set(bulbs)

    for row, col in bulbs:
        if not board.is_white(row, col):
            return False

    if has_bulb_conflict(board, bulbs):
        return False

    if not check_numbered_cells(board, bulbs):
        return False

    if not all_white_cells_illuminated(board, bulbs):
        return False

    return True


def validate_partial_solution(board, bulbs, empty=None):
    bulbs = set(bulbs)
    empty = set(empty) if empty else set()

    for row, col in bulbs:
        if not board.is_white(row, col):
            return False

    if has_bulb_conflict(board, bulbs):
        return False

    lit = get_lit_cells(board, bulbs)

    forbidden = set(lit) | empty

    for row, col, required in board.get_numbered_cells():
        neighbors = board.get_adjacent_white_cells(row, col)

        current_bulbs = sum(
            1 for cell in neighbors if cell in bulbs
        )

        available = sum(
            1 for cell in neighbors
            if cell not in bulbs and cell not in lit and cell not in empty
        )

        if current_bulbs > required:
            return False

        if current_bulbs + available < required:
            return False

        if current_bulbs == required:
            forbidden.update(
                cell for cell in neighbors if cell not in bulbs
            )

    for cell in board.visible:
        if cell in lit:
            continue

        if all(other in forbidden for other in board.visible[cell]):
            return False

    return True
