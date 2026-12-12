import random
from dataclasses import dataclass

from board import is_valid_solution, get_lit_cells
from board.board import bulbs_to_chromosome, chromosome_to_bulbs
from board.validation import evaluate

from .genetic import (
    DEFAULT_WEIGHTS,
    CROSSOVERS,
    MUTATIONS,
    GAResult,
    compute_penalty,
    random_chromosome,
    make_selector,
    select_survivors,
    check_operator_names,
)


@dataclass
class MAResult(GAResult):
    repairs: int = 0


def adjacent_bulb_count(board, bulbs, row, col):
    return sum(
        1 for cell in board.get_adjacent_white_cells(row, col)
        if cell in bulbs
    )


def conflict_count(board, bulbs, bulb):
    return sum(
        1 for cell in board.visible[bulb]
        if cell != bulb and cell in bulbs
    )


def forbidden_cells(board, bulbs, lit):
    forbidden = set(lit)

    for row, col, required in board.get_numbered_cells():
        if adjacent_bulb_count(board, bulbs, row, col) >= required:
            forbidden.update(
                cell for cell in board.get_adjacent_white_cells(row, col)
                if cell not in bulbs
            )

    return forbidden


def remove_bulbs_next_to_zero(board, bulbs):
    for row, col, required in board.get_numbered_cells():
        if required == 0:
            for cell in board.get_adjacent_white_cells(row, col):
                bulbs.discard(cell)


def resolve_conflicts(board, bulbs):
    while True:
        worst, worst_count = None, 0

        for bulb in sorted(bulbs):
            count = conflict_count(board, bulbs, bulb)

            if count > worst_count:
                worst, worst_count = bulb, count

        if worst is None:
            return

        bulbs.remove(worst)


def remove_excess_number_bulbs(board, bulbs):
    for row, col, required in board.get_numbered_cells():
        around = sorted(
            cell for cell in board.get_adjacent_white_cells(row, col)
            if cell in bulbs
        )

        for cell in around[required:]:
            bulbs.remove(cell)


def apply_number_rule(board, bulbs):
    lit = get_lit_cells(board, bulbs)
    forbidden = forbidden_cells(board, bulbs, lit)

    for row, col, required in board.get_numbered_cells():
        current = adjacent_bulb_count(board, bulbs, row, col)
        missing = required - current

        if missing <= 0:
            continue

        free = [
            cell for cell in board.get_adjacent_white_cells(row, col)
            if cell not in bulbs and cell not in forbidden
        ]

        if len(free) == missing:
            bulbs.add(free[0])
            return True

    return False


def apply_single_source_rule(board, bulbs):
    lit = get_lit_cells(board, bulbs)
    forbidden = forbidden_cells(board, bulbs, lit)

    for cell in board.get_white_cells():
        if cell in lit:
            continue

        sources = [
            other for other in board.visible[cell]
            if other not in forbidden
        ]

        if len(sources) == 1:
            bulbs.add(sources[0])
            return True

    return False


def deterministic_repair(board, bulbs, max_steps=None):
    bulbs = {b for b in bulbs if board.is_white(*b)}

    remove_bulbs_next_to_zero(board, bulbs)
    resolve_conflicts(board, bulbs)
    remove_excess_number_bulbs(board, bulbs)

    max_steps = max_steps or len(board.visible) + 1

    for _ in range(max_steps):
        if apply_number_rule(board, bulbs):
            continue

        if apply_single_source_rule(board, bulbs):
            continue

        break

    return bulbs


def hill_climb(board, chromosome, weights=None, max_passes=2, rng=None):
    rng = rng or random.Random(0)
    current = chromosome[:]
    best = compute_penalty(board, current, weights)
    order = list(range(len(current)))

    for _ in range(max_passes):
        improved = False
        rng.shuffle(order)

        for i in order:
            if best == 0:
                return current, best

            current[i] = 1 - current[i]
            penalty = compute_penalty(board, current, weights)

            if penalty < best:
                best = penalty
                improved = True
            else:
                current[i] = 1 - current[i]

        if not improved:
            break

    return current, best


def local_search(board, chromosome, weights=None,
                 use_hill_climbing=True, hill_climb_passes=2, rng=None):
    bulbs = chromosome_to_bulbs(board, chromosome)
    repaired = bulbs_to_chromosome(board, deterministic_repair(board, bulbs))
    penalty = compute_penalty(board, repaired, weights)

    if use_hill_climbing and penalty > 0:
        climbed, climbed_penalty = hill_climb(
            board, repaired, weights, hill_climb_passes, rng
        )

        if climbed_penalty < penalty:
            again = bulbs_to_chromosome(
                board,
                deterministic_repair(board, chromosome_to_bulbs(board, climbed))
            )
            again_penalty = compute_penalty(board, again, weights)

            if again_penalty <= climbed_penalty:
                return again, again_penalty

            return climbed, climbed_penalty

    return repaired, penalty


def memetic_algorithm(
    board,
    population_size=50,
    generations=1000,
    crossover_rate=0.9,
    mutation_rate=0.05,
    tournament_size=3,
    elite_size=2,
    bulb_probability=0.2,
    crossover="uniform",
    weights=None,
    local_search_rate=1.0,
    use_hill_climbing=False,
    hill_climb_passes=2,
    stagnation_limit=10,
    immigrant_ratio=0.5,
    seed=None,
    verbose=False,
    selection="tournament",
    mutation="bit_flip",
    survivor="generational",
    on_generation=None,
):
    rng = random.Random(seed)
    weights = weights or DEFAULT_WEIGHTS
    length = len(bulbs_to_chromosome(board, set()))

    check_operator_names(selection, crossover, mutation, survivor)

    if length == 0:
        empty = set()
        solved = is_valid_solution(board, empty)
        return MAResult(
            solution=empty if solved else None,
            best_bulbs=empty,
            best_fitness=1.0 / (1.0 + compute_penalty(board, [], weights)),
            best_penalty=compute_penalty(board, [], weights),
            best_scores=evaluate(board, empty),
            generations=0,
        )

    population_size = max(population_size, 2)
    tournament_size = max(1, min(tournament_size, population_size))
    elite_size = max(0, min(elite_size, population_size))
    mutation_rate = mutation_rate if mutation_rate is not None else 1.0 / length
    crossover_fn = CROSSOVERS[crossover]
    mutate_fn = MUTATIONS[mutation]
    select_fn = make_selector(selection, tournament_size)
    n_children = (population_size - elite_size if survivor == "generational"
                  else population_size)
    repairs = 0

    def improve(chrom):
        nonlocal repairs

        if rng.random() >= local_search_rate:
            return chrom, compute_penalty(board, chrom, weights)

        new_chrom, penalty = local_search(
            board, chrom, weights, use_hill_climbing, hill_climb_passes, rng
        )

        if new_chrom != chrom:
            repairs += 1

        return new_chrom, penalty

    population, penalties = [], []

    for _ in range(population_size):
        chrom, penalty = improve(random_chromosome(length, bulb_probability, rng))
        population.append(chrom)
        penalties.append(penalty)

    best_index = min(range(population_size), key=lambda i: penalties[i])
    best_chrom = population[best_index][:]
    best_penalty = penalties[best_index]

    history = [best_penalty]
    avg_history = [sum(penalties) / population_size]
    stagnant = 0
    generation = 0
    stopped = bool(on_generation and on_generation(0, best_penalty, avg_history[0], best_chrom))

    for generation in range(1, generations + 1):
        if best_penalty == 0 or stopped:
            generation -= 1
            break

        children, child_penalties = [], []

        while len(children) < n_children:
            p1 = select_fn(population, penalties, rng)
            p2 = select_fn(population, penalties, rng)

            if rng.random() < crossover_rate:
                c1, c2 = crossover_fn(p1, p2, rng)
            else:
                c1, c2 = p1[:], p2[:]

            for child in (c1, c2):
                if len(children) >= n_children:
                    break

                child = mutate_fn(child, mutation_rate, rng)
                child, penalty = improve(child)
                children.append(child)
                child_penalties.append(penalty)

        population, penalties = select_survivors(
            survivor, population, penalties, children, child_penalties,
            population_size, elite_size,
        )

        gen_best = min(range(population_size), key=lambda i: penalties[i])

        if penalties[gen_best] < best_penalty:
            best_penalty = penalties[gen_best]
            best_chrom = population[gen_best][:]
            stagnant = 0
        else:
            stagnant += 1

        history.append(best_penalty)
        avg_history.append(sum(penalties) / population_size)

        if verbose and (generation % 10 == 0 or best_penalty == 0):
            print(f"Gen {generation:5d} | best penalty = {best_penalty}")

        if on_generation and on_generation(
                generation, best_penalty, avg_history[-1], best_chrom):
            stopped = True

        if stagnation_limit and stagnant >= stagnation_limit:
            count = max(1, int(population_size * immigrant_ratio))
            worst = sorted(
                range(population_size), key=lambda i: penalties[i]
            )[-count:]

            for i in worst:
                population[i], penalties[i] = improve(
                    random_chromosome(length, bulb_probability, rng)
                )

            stagnant = 0

    best_bulbs = chromosome_to_bulbs(board, best_chrom)
    solution = best_bulbs if is_valid_solution(board, best_bulbs) else None

    return MAResult(
        solution=solution,
        best_bulbs=best_bulbs,
        best_fitness=1.0 / (1.0 + best_penalty),
        best_penalty=best_penalty,
        best_scores=evaluate(board, best_bulbs),
        generations=generation,
        history=history,
        avg_history=avg_history,
        stopped=stopped,
        repairs=repairs,
    )


def memetic_search(board, **kwargs):
    return memetic_algorithm(board, **kwargs).solution
