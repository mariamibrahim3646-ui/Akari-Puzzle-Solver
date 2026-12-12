import random
from typing import Optional
from dataclasses import dataclass, field

from board import is_valid_solution
from board.board import bulbs_to_chromosome, chromosome_to_bulbs
from board.validation import evaluate


DEFAULT_WEIGHTS = {
    "unlit": 1.0,
    "conflict": 3.0,
    "number": 3.0,
}


@dataclass
class GAResult:
    solution: Optional[set]
    best_bulbs: set
    best_fitness: float
    best_penalty: float
    best_scores: tuple
    generations: int
    history: list = field(default_factory=list)
    avg_history: list = field(default_factory=list)
    stopped: bool = False

    @property
    def solved(self):
        return self.solution is not None


def compute_penalty(board, chromosome, weights=None):
    weights = weights or DEFAULT_WEIGHTS
    bulbs = chromosome_to_bulbs(board, chromosome)
    unlit, conflicts, violations = evaluate(board, bulbs)

    return (
        weights["unlit"] * unlit
        + weights["conflict"] * conflicts
        + weights["number"] * violations
    )


def fitness(board, chromosome, weights=None):
    return 1.0 / (1.0 + compute_penalty(board, chromosome, weights))


def random_chromosome(length, bulb_probability, rng):
    return [1 if rng.random() < bulb_probability else 0 for _ in range(length)]


def tournament_selection(population, penalties, tournament_size, rng):
    contenders = rng.sample(range(len(population)), tournament_size)
    best = min(contenders, key=lambda i: penalties[i])
    return population[best]


def roulette_selection(population, penalties, rng):
    weights = [1.0 / (1.0 + p) for p in penalties]
    return rng.choices(population, weights=weights, k=1)[0]


def rank_selection(population, penalties, rng):
    n = len(population)
    order = sorted(range(n), key=lambda i: penalties[i])
    weights = [n - rank for rank in range(n)]
    return population[rng.choices(order, weights=weights, k=1)[0]]


SELECTIONS = ("tournament", "roulette", "rank")


def make_selector(name, tournament_size):
    if name == "tournament":
        return lambda pop, pen, rng: tournament_selection(pop, pen, tournament_size, rng)
    if name == "roulette":
        return roulette_selection
    if name == "rank":
        return rank_selection
    raise ValueError(f"Unknown selection: {name}")


def uniform_crossover(parent1, parent2, rng):
    child1, child2 = [], []

    for g1, g2 in zip(parent1, parent2):
        if rng.random() < 0.5:
            child1.append(g1)
            child2.append(g2)
        else:
            child1.append(g2)
            child2.append(g1)

    return child1, child2


def single_point_crossover(parent1, parent2, rng):
    if len(parent1) < 2:
        return parent1[:], parent2[:]

    point = rng.randint(1, len(parent1) - 1)
    return (
        parent1[:point] + parent2[point:],
        parent2[:point] + parent1[point:],
    )


def two_point_crossover(parent1, parent2, rng):
    if len(parent1) < 3:
        return single_point_crossover(parent1, parent2, rng)

    a, b = sorted(rng.sample(range(1, len(parent1)), 2))
    return (
        parent1[:a] + parent2[a:b] + parent1[b:],
        parent2[:a] + parent1[a:b] + parent2[b:],
    )


def bit_flip_mutation(chromosome, mutation_rate, rng):
    return [1 - g if rng.random() < mutation_rate else g for g in chromosome]


def swap_mutation(chromosome, mutation_rate, rng):
    child = chromosome[:]
    n = len(child)

    for i in range(n):
        if rng.random() < mutation_rate:
            j = rng.randrange(n)
            child[i], child[j] = child[j], child[i]

    return child


CROSSOVERS = {
    "uniform": uniform_crossover,
    "single_point": single_point_crossover,
    "two_point": two_point_crossover,
}

MUTATIONS = {
    "bit_flip": bit_flip_mutation,
    "swap": swap_mutation,
}

SURVIVORS = ("generational", "mu_plus_lambda")


def select_survivors(survivor, parents, parent_penalties,
                     children, child_penalties, population_size, elite_size):
    if survivor == "generational":
        order = sorted(range(len(parents)), key=lambda i: parent_penalties[i])
        elite = order[:elite_size]
        room = population_size - len(elite)
        return (
            [parents[i][:] for i in elite] + children[:room],
            [parent_penalties[i] for i in elite] + child_penalties[:room],
        )

    if survivor == "mu_plus_lambda":
        pool = parents + children
        pool_penalties = parent_penalties + child_penalties
        order = sorted(range(len(pool)), key=lambda i: pool_penalties[i])
        best = order[:population_size]
        return [pool[i][:] for i in best], [pool_penalties[i] for i in best]

    raise ValueError(f"Unknown survivor selection: {survivor}")


def check_operator_names(selection, crossover, mutation, survivor):
    if selection not in SELECTIONS:
        raise ValueError(f"Unknown selection: {selection}")
    if crossover not in CROSSOVERS:
        raise ValueError(f"Unknown crossover: {crossover}")
    if mutation not in MUTATIONS:
        raise ValueError(f"Unknown mutation: {mutation}")
    if survivor not in SURVIVORS:
        raise ValueError(f"Unknown survivor selection: {survivor}")


def genetic_algorithm(
    board,
    population_size=100,
    generations=1000,
    crossover_rate=0.9,
    mutation_rate=None,
    tournament_size=3,
    elite_size=2,
    bulb_probability=0.2,
    crossover="uniform",
    weights=None,
    stagnation_limit=100,
    immigrant_ratio=0.3,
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
        return GAResult(
            solution=empty if solved else None,
            best_bulbs=empty,
            best_fitness=fitness(board, [], weights),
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

    def score(chrom):
        return compute_penalty(board, chrom, weights)

    population = [
        random_chromosome(length, bulb_probability, rng)
        for _ in range(population_size)
    ]
    penalties = [score(c) for c in population]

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

        children = []

        while len(children) < n_children:
            p1 = select_fn(population, penalties, rng)
            p2 = select_fn(population, penalties, rng)

            if rng.random() < crossover_rate:
                c1, c2 = crossover_fn(p1, p2, rng)
            else:
                c1, c2 = p1[:], p2[:]

            children.append(mutate_fn(c1, mutation_rate, rng))

            if len(children) < n_children:
                children.append(mutate_fn(c2, mutation_rate, rng))

        child_penalties = [score(c) for c in children]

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

        if verbose and (generation % 50 == 0 or best_penalty == 0):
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
                population[i] = random_chromosome(length, bulb_probability, rng)
                penalties[i] = score(population[i])

            stagnant = 0

    best_bulbs = chromosome_to_bulbs(board, best_chrom)
    solution = best_bulbs if is_valid_solution(board, best_bulbs) else None

    return GAResult(
        solution=solution,
        best_bulbs=best_bulbs,
        best_fitness=1.0 / (1.0 + best_penalty),
        best_penalty=best_penalty,
        best_scores=evaluate(board, best_bulbs),
        generations=generation,
        history=history,
        avg_history=avg_history,
        stopped=stopped,
    )


def genetic_search(board, **kwargs):
    return genetic_algorithm(board, **kwargs).solution
