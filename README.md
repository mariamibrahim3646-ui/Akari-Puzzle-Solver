# Akari (Light Up) Solver

Solves Akari puzzles with three algorithms:
Backtracking, a Genetic Algorithm (GA) and a Memetic Algorithm (MA = GA + local search).
Python 3.10+. No third-party packages are needed, except `matplotlib`
for the experiment graphs only (`pip install matplotlib`).

## Run

    python gui.py                           # graphical interface (recommended)
    python main.py                          # console menu
    python run_tests.py                     # all automated tests (114)
    python -m experiments.experiments       # main experiments (about 7 minutes)
    python -m experiments.parameter_study   # effect of each GA / MA option (about 10 minutes)

## GUI (`gui.py`)

Only the Python standard library is needed (tkinter).

**Inputs**
- Puzzle: built-in list, *Open file*, or *Random puzzle* (choose the size).
- Click a white cell to place / remove a bulb yourself.
- Algorithm: Backtracking, GA, MA, or *Run all three*.
- GA / MA settings: population size, generations, crossover rate, mutation rate,
  elite size, seed, parent selection, crossover, mutation and survivor selection.

**Outputs**
- The board with bulbs, lit cells, numbers in green (correct) or red (wrong),
  and unlit cells in pink when the result is not a solution.
- Result panel: time, generations, fitness, penalty, unlit cells, conflicts, wrong numbers,
  backtracking states, MA local-search repairs.
- Separate **GA plot** and **MA plot** (best and average penalty per generation).
- Results table of every run.

## Project structure

    board/        Board class, puzzle loading, validation functions, random puzzle generator
    solvers/      backtracking.py, genetic.py, memetic.py, runner.py
    puzzles/      puzzle files: easy_5x5, medium_7x7, assignment_10x10,
                  hard_10x10, large_14x14   ('.' white, '#' black, '0'-'4' numbered)
    testing/      unit tests
    experiments/  experiments.py, results.csv, summary.csv, graphs (.png),
                  parameter_study.py + parameter_study/ (csv and graphs)
    gui.py        graphical interface
    main.py       console menu

The `assignment_10x10` puzzle is the one from the assignment sheet. It has exactly one
solution, which matches the solution shown on the sheet. The other puzzles were generated
from a known solution, so each of them is solvable.

## Board representation

- Grid of cells: white `.`, black `#`, numbered black `0`-`4`.
- `board.visible[(r, c)]` = all white cells a bulb at `(r, c)` lights (row and column, stopped by black cells).
- A solution is a set of `(row, col)` bulb positions.
- Bulb helpers: `board.add_bulb`, `board.remove_bulb`, `board.has_bulb`.
- `is_valid_solution` checks: bulbs only on white cells, no two bulbs see each other,
  every number has exactly that many bulbs around it, every white cell is lit.

## Algorithms

**Backtracking** - goes through the white cells one by one and tries "bulb" then "no bulb".
After every choice `validate_partial_solution` prunes the branch if a bulb sees another bulb,
a number has too many bulbs or cannot get enough, or an unlit cell can no longer be lit.
Cells already decided as "no bulb" are passed in as `empty`, which makes the pruning much
stronger (10x10 assignment puzzle: about 142 s before, about 0.03 s now).

It also counts the visited states and the backtracks (shown in the GUI).

**Genetic Algorithm** - chromosome = binary list, one gene per white cell (1 = bulb).
Penalty = 1 x unlit cells + 3 x bulb conflicts + 3 x violated numbers; fitness = 1 / (1 + penalty).
Every operator can be chosen by name:

| Step | Options (default first) |
|---|---|
| Parent selection (`selection`) | `tournament` (best of k random), `roulette` (chance proportional to fitness), `rank` (linear ranking) |
| Crossover (`crossover`) | `uniform`, `single_point`, `two_point` |
| Mutation (`mutation`) | `bit_flip` (each gene flips with the mutation rate), `swap` (genes swap places: a bulb moves, the bulb count stays) |
| Survivor selection (`survivor`) | `generational` (children replace parents, the `elite_size` best parents survive = elitism), `mu_plus_lambda` (parents and children compete, the best survive) |

Random immigrants replace the worst part of the population when the search is stuck.

**Memetic Algorithm** - the same loop as the GA, but every new chromosome goes through a local search
and the repaired chromosome replaces the original:
1. Clean-up: remove bulbs next to a 0, bulbs that see other bulbs, extra bulbs around a number.
2. Number rule: a number that needs k more bulbs and has exactly k free neighbours gets bulbs there (a `4` is surrounded at once).
3. Single-source rule: an unlit cell that can be lit from only one position gets a bulb there.

## Common result object

`run_backtracking`, `run_genetic`, `run_memetic` (in `solvers/runner.py`) all return a `SolverResult`:
`algorithm_name, solution, solved, is_valid, execution_time, best_fitness, best_penalty, generations,
history, avg_history, best_bulbs, best_scores, nodes, backtracks, repairs, stopped`
(`history` = best penalty per generation, `avg_history` = average penalty of the population per
generation; the GA / MA fields are empty for Backtracking and `nodes` / `backtracks` only exist for it).

    from board import load_puzzle_from_file
    from solvers import run_memetic

    board = load_puzzle_from_file("puzzles/assignment_10x10.txt")
    result = run_memetic(board, seed=0)
    print(result.solved, result.is_valid, result.execution_time)

## Parameters

| Parameter | GA default | MA default |
|---|---|---|
| population_size | 100 | 50 |
| generations | 1000 | 1000 |
| crossover_rate | 0.9 | 0.9 |
| mutation_rate | 1 / chromosome length | 0.05 |
| tournament_size | 3 | 3 |
| elite_size | 2 | 2 |
| bulb_probability | 0.2 | 0.2 |
| stagnation_limit | 100 | 10 |
| immigrant_ratio | 0.3 | 0.5 |
| local_search_rate | - | 1.0 |
| selection | tournament | tournament |
| crossover | uniform | uniform |
| mutation | bit_flip | bit_flip |
| survivor | generational | generational |

## Experiments

`experiments/experiments.py` runs every algorithm on every puzzle. GA and MA use the **same**
shared parameters (population 50, 500 generations, mutation 0.02, stagnation 20, immigrants 0.3)
and the same 30 seeds (0-29). Backtracking is deterministic, so it runs once per puzzle.
Results are in `results.csv` (every run) and `summary.csv`; graphs: `success_rate.png`,
`execution_time.png`, `convergence.png`.

Summary (success rate / average time in seconds):

| Puzzle | Backtracking | GA | MA |
|---|---|---|---|
| easy_5x5 | 1.00 / 0.001 | 0.90 / 0.090 | 1.00 / 0.009 |
| medium_7x7 | 1.00 / 0.006 | 0.30 / 0.932 | 1.00 / 0.029 |
| assignment_10x10 | 1.00 / 0.035 | 0.00 / 2.004 | 0.90 / 1.997 |
| hard_10x10 | 1.00 / 0.017 | 0.07 / 2.352 | 1.00 / 0.113 |
| large_14x14 | 1.00 / 0.045 | 0.00 / 4.540 | 0.97 / 1.751 |

(Times depend on the computer.)

With its own default parameters (table above) the MA solved the assignment puzzle and the
14x14 puzzle in 30 out of 30 seeds.
Separate GA and MA performance plots (best and average penalty of the population per generation,
mean of 30 runs, one panel per puzzle): `ga_performance.png`, `ma_performance.png`.

### Parameter study (`experiments/parameter_study.py`)

One option is changed at a time; everything else stays at the baseline (population 50,
300 generations, tournament k = 3, uniform crossover, bit-flip mutation 0.02, generational
survivors with elitism 2). 10 seeds per setting. GA on `medium_7x7`, MA on `assignment_10x10`
(on the 10x10 puzzles the plain GA almost never succeeds, so its options could not be compared there).
Results: `experiments/parameter_study/parameter_study.csv`, one graph per factor
(success rate + separate GA / MA convergence curves).

Success rate (GA / MA):

| Factor | Options -> success rate |
|---|---|
| Parent selection | tournament 0.3 / 0.8, roulette 0.4 / 0.6, rank 0.2 / 0.8 |
| Crossover | uniform 0.3 / 0.8, single-point 0.6 / 0.3, two-point 0.5 / 0.6 |
| Mutation | bit-flip 0.3 / 0.8, swap 0.2 / 1.0 |
| Mutation rate | 0.01: 0.3 / 0.8, 0.02: 0.3 / 0.8, 0.05: 0.7 / 0.7, 0.1: 0.4 / 0.8 |
| Population size | 20: 0.3 / 0.3, 50: 0.3 / 0.8, 100: 0.8 / 1.0 |
| Survivor selection | generational without elitism 0.4 / 0.5, generational + elitism 0.3 / 0.8, mu + lambda 0.7 / 0.9 |
| Local search (MA only) | rate 0: 0.0, rate 0.5: 0.7, rate 1.0: 0.8 |

Main observations:
- **Local search** is the most important factor: without it the MA solves 0 of 10 runs on the
  10x10 puzzle, with it 8 of 10.
- **Population size** helps both algorithms (more diversity), at the cost of more time per generation.
- **Survivor selection:** (mu + lambda) is the best for both; for the MA, elitism clearly helps
  (0.5 -> 0.8) because good repaired chromosomes are never lost.
- **Swap mutation** suits the MA (1.0): it moves a bulb instead of adding / removing one, and the
  local search then completes the board. For the plain GA bit-flip is as good or better.
- **Crossover:** single-point is best for the GA (it keeps neighbouring genes = rows together),
  but worst for the MA; uniform is the best default for the MA.
- **Parent selection** has a smaller effect; tournament and rank are good for the MA, roulette is
  slightly better for the GA on the small puzzle.
- With only 10 seeds, differences of about 0.1-0.2 are within random variation.

Conclusion: the local search makes the evolutionary algorithm far stronger than the plain GA.
The improved Backtracking is the fastest on all these puzzles; it is exact, while GA and MA are
heuristic (they depend on random seeds and can fail).
