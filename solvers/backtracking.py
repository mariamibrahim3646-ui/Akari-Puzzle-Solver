from board import validate_partial_solution, is_valid_solution


class SearchStopped(Exception):
    pass


def backtracking_search(board, stats=None, should_stop=None):
    white_cells = board.get_white_cells()
    bulbs = set()
    empty = set()
    counters = {"nodes": 0, "backtracks": 0, "stopped": False}

    def backtrack(index):
        counters["nodes"] += 1

        if should_stop is not None and counters["nodes"] % 500 == 0 and should_stop():
            raise SearchStopped

        if not validate_partial_solution(board, bulbs, empty):
            return False

        if index == len(white_cells):
            return is_valid_solution(board, bulbs)

        cell = white_cells[index]

        bulbs.add(cell)

        if backtrack(index + 1):
            return True

        bulbs.remove(cell)
        counters["backtracks"] += 1

        empty.add(cell)

        if backtrack(index + 1):
            return True

        empty.remove(cell)
        counters["backtracks"] += 1

        return False

    try:
        found = backtrack(0)
    except SearchStopped:
        found = False
        counters["stopped"] = True

    if stats is not None:
        stats.update(counters)

    if found:
        return bulbs.copy()

    return None
