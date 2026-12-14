import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

from board import Board, load_puzzle_from_file, generate_puzzle
from board.board import WHITE, DIRECTIONS
from board.validation import evaluate
from solvers import run_backtracking, run_genetic, run_memetic
from solvers.genetic import SELECTIONS, CROSSOVERS, MUTATIONS, SURVIVORS

PUZZLE_FOLDER = Path(__file__).resolve().parent / "puzzles"
PUZZLE_ORDER = ["easy_5x5", "medium_7x7", "assignment_10x10", "hard_10x10", "large_14x14"]

BG = "#f4f5f7"
CELL_WHITE = "#ffffff"
CELL_LIT = "#fff3bf"
CELL_UNLIT = "#ffd8d8"
CELL_BLACK = "#2b2d42"
GRID_LINE = "#adb5bd"
BULB = "#ffd43b"
BULB_EDGE = "#e67700"
NUM_OK = "#69db7c"
NUM_BAD = "#ff6b6b"
GA_COLOR = "#1c7ed6"
MA_COLOR = "#e8590c"


def lit_cells(grid, bulbs):
    rows, cols = len(grid), len(grid[0])
    lit = set()
    for r, c in bulbs:
        lit.add((r, c))
        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            while 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == WHITE:
                lit.add((nr, nc))
                nr += dr
                nc += dc
    return lit


class Plot(tk.Canvas):
    def __init__(self, master, title, color):
        super().__init__(master, bg="white", highlightthickness=0, height=180)
        self.title = title
        self.color = color
        self.best = []
        self.avg = []
        self.bind("<Configure>", lambda e: self.draw())

    def set_data(self, best, avg):
        self.best, self.avg = list(best), list(avg)
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        x0, y0, x1, y1 = 45, 28, w - 12, h - 28
        self.create_text(w / 2, 12, text=self.title, font=("Arial", 10, "bold"))
        self.create_rectangle(x0, y0, x1, y1, outline="#ced4da")
        if not self.best:
            self.create_text((x0 + x1) / 2, (y0 + y1) / 2, text="No run yet", fill="gray")
            return

        n = len(self.best)
        ymax = max(max(self.best), max(self.avg), 1)
        xmax = max(n - 1, 1)

        def px(i):
            return x0 + (x1 - x0) * i / xmax

        def py(v):
            return y1 - (y1 - y0) * v / ymax

        self.create_text(x0 - 5, y0, anchor="e", text=f"{ymax:.0f}", font=("Arial", 8))
        self.create_text(x0 - 5, y1, anchor="e", text="0", font=("Arial", 8))
        self.create_text(x0, y1 + 4, anchor="n", text="0", font=("Arial", 8))
        self.create_text(x1, y1 + 4, anchor="n", text=str(n - 1), font=("Arial", 8))
        self.create_text((x0 + x1) / 2, y1 + 14, text="generation", font=("Arial", 8))

        for values, dash, width in ((self.avg, (4, 3), 1), (self.best, None, 2)):
            if not values:
                continue

            if len(values) == 1:
                # a single generation: a line would have zero length, so mark the point
                x, y = (x0 + x1) / 2, py(values[0])
                self.create_oval(x - 4, y - 4, x + 4, y + 4,
                                 fill="white" if dash else self.color,
                                 outline=self.color, width=width)
                continue

            points = []
            for i, v in enumerate(values):
                points += [px(i), py(v)]
            self.create_line(*points, fill=self.color, width=width, dash=dash)

        self.create_line(x1 - 120, y0 + 10, x1 - 100, y0 + 10, fill=self.color, width=2)
        self.create_text(x1 - 95, y0 + 10, anchor="w", text="best penalty", font=("Arial", 8))
        self.create_line(x1 - 120, y0 + 24, x1 - 100, y0 + 24, fill=self.color, dash=(4, 3))
        self.create_text(x1 - 95, y0 + 24, anchor="w", text="average penalty", font=("Arial", 8))


class AkariApp:
    def __init__(self, root):
        self.root = root
        root.title("Akari Solver - Backtracking / GA / MA")
        root.configure(bg=BG)

        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(1290, int(sw * 0.9)), min(720, int(sh * 0.88))
        root.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 3}")
        root.minsize(900, 560)

        self.board = None
        self.bulbs = set()
        self.show_unlit = False
        self.messages = queue.Queue()
        self.running = False
        self.run_all = False
        self.run_seed = None

        ttk.Style().theme_use("clam")
        self.build()

        names = self.puzzle_names()
        if names:
            first = "assignment_10x10" if "assignment_10x10" in names else names[0]
            self.puzzle_var.set(first)
            self.load_puzzle()
        self.root.after(100, self.check_messages)

    def build(self):
        left = ttk.Frame(self.root, padding=8)
        left.pack(side="left", fill="y")

        box = ttk.LabelFrame(left, text="Puzzle", padding=6)
        box.pack(fill="x")
        self.puzzle_var = tk.StringVar()
        combo = ttk.Combobox(box, textvariable=self.puzzle_var, values=self.puzzle_names(),
                             state="readonly", width=22)
        combo.pack(fill="x")
        combo.bind("<<ComboboxSelected>>", lambda e: self.load_puzzle())
        ttk.Button(box, text="Open file...", command=self.open_file).pack(fill="x", pady=(6, 0))
        size_row = ttk.Frame(box)
        size_row.pack(fill="x", pady=(6, 0))
        ttk.Label(size_row, text="Size").pack(side="left")
        self.size_var = tk.StringVar(value="7")
        ttk.Spinbox(size_row, from_=4, to=15, width=4, textvariable=self.size_var).pack(side="left", padx=5)
        ttk.Button(size_row, text="Random puzzle", command=self.random_puzzle).pack(side="left", fill="x", expand=True)

        box = ttk.LabelFrame(left, text="Algorithm", padding=6)
        box.pack(fill="x", pady=6)
        self.algo_var = tk.StringVar(value="Memetic")
        for value, text in (("Backtracking", "Backtracking"), ("Genetic", "Genetic Algorithm (GA)"),
                            ("Memetic", "Memetic Algorithm (MA)"), ("All", "Run all three")):
            ttk.Radiobutton(box, text=text, value=value, variable=self.algo_var).pack(anchor="w")

        box = ttk.LabelFrame(left, text="GA / MA settings", padding=6)
        box.pack(fill="x")
        self.params = {}
        fields = [
            ("population_size", "Population size", "100"),
            ("generations", "Generations", "1000"),
            ("crossover_rate", "Crossover rate", "0.9"),
            ("mutation_rate", "Mutation rate", "auto"),
            ("elite_size", "Elite size", "2"),
            ("seed", "Seed", "0"),
        ]
        row = 0
        for key, label, default in fields:
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w")
            self.params[key] = tk.StringVar(value=default)
            ttk.Entry(box, textvariable=self.params[key], width=12).grid(row=row, column=1)
            row += 1
        choices = [
            ("selection", "Selection", SELECTIONS),
            ("crossover", "Crossover", tuple(CROSSOVERS)),
            ("mutation", "Mutation", tuple(MUTATIONS)),
            ("survivor", "Survivors", SURVIVORS),
        ]
        for key, label, options in choices:
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w")
            self.params[key] = tk.StringVar(value=options[0])
            ttk.Combobox(box, textvariable=self.params[key], values=options,
                         state="readonly", width=10).grid(row=row, column=1)
            row += 1

        ttk.Label(box, text="LS rate").grid(row=row, column=0, sticky="w")
        self.params["local_search_rate"] = tk.StringVar(value="1.0")
        ttk.Entry(box, textvariable=self.params["local_search_rate"],
                  width=12).grid(row=row, column=1)
        row += 1

        buttons = ttk.Frame(left)
        buttons.pack(fill="x", pady=(4, 0))
        self.solve_btn = ttk.Button(buttons, text="SOLVE", command=self.solve)
        self.solve_btn.pack(side="left", fill="x", expand=True, ipady=3)
        ttk.Button(buttons, text="Clear", command=self.clear).pack(side="left", padx=(4, 0), ipady=3)

        self.status = ttk.Label(left, text="", foreground="gray")
        self.status.pack(fill="x", pady=(2, 0))

        center = ttk.Frame(self.root, padding=(0, 10))
        center.pack(side="left", fill="both", expand=True)
        self.title_label = ttk.Label(center, font=("Arial", 11, "bold"))
        self.title_label.pack(anchor="w")
        self.canvas = tk.Canvas(center, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw_board())
        self.canvas.bind("<Button-1>", self.on_click)

        right = ttk.Frame(self.root, padding=10, width=550)
        right.pack(side="left", fill="both")
        right.pack_propagate(False)
        self.result_text = tk.Text(right, height=14, font=("Consolas", 10), relief="flat")
        self.result_text.pack(fill="x")
        tabs = ttk.Notebook(right)
        tabs.pack(fill="both", expand=True, pady=(8, 0))
        self.ga_plot = Plot(tabs, "GA - penalty per generation", GA_COLOR)
        self.ma_plot = Plot(tabs, "MA - penalty per generation", MA_COLOR)
        table_frame = ttk.Frame(tabs)
        tabs.add(self.ga_plot, text="GA plot")
        tabs.add(self.ma_plot, text="MA plot")
        tabs.add(table_frame, text="Results table")
        self.tabs = tabs

        cols = ("Puzzle", "Algorithm", "Solved", "Time (s)", "Gens", "Penalty", "Seed")
        widths = (134, 95, 61, 69, 50, 65, 48)
        self.table = ttk.Treeview(table_frame, columns=cols, show="headings")
        for c, w in zip(cols, widths):
            self.table.heading(c, text=c)
            self.table.column(c, width=w, anchor="center")
        self.table.pack(fill="both", expand=True)
        ttk.Button(table_frame, text="Clear table",
                   command=self.clear_table).pack(side="bottom", fill="x", pady=(4, 0))
        xscroll = ttk.Scrollbar(table_frame, orient="horizontal",
                                command=self.table.xview)
        xscroll.pack(side="bottom", fill="x")
        self.table.configure(xscrollcommand=xscroll.set)

    def puzzle_names(self):
        found = {p.stem for p in PUZZLE_FOLDER.glob("*.txt")}
        return [n for n in PUZZLE_ORDER if n in found] + sorted(found - set(PUZZLE_ORDER))

    def set_board(self, board, name):
        self.board = board
        self.name = name
        self.bulbs = set()
        self.show_unlit = False
        self.ga_plot.set_data([], [])
        self.ma_plot.set_data([], [])
        self.write_result(f"Puzzle: {name}\nSize: {board.rows} x {board.cols}\n\n"
                          "Choose an algorithm and press SOLVE.\n"
                          "You can also click cells to place bulbs.")
        self.draw_board()

    def load_puzzle(self):
        if self.running:
            return
        name = self.puzzle_var.get()
        self.set_board(load_puzzle_from_file(PUZZLE_FOLDER / f"{name}.txt"), name)

    def open_file(self):
        if self.running:
            return
        path = filedialog.askopenfilename(initialdir=PUZZLE_FOLDER, filetypes=[("Text", "*.txt")])
        if not path:
            return
        try:
            board = load_puzzle_from_file(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Error", str(exc))
            return
        self.puzzle_var.set("")
        self.set_board(board, Path(path).stem)

    def random_puzzle(self):
        if self.running:
            return
        try:
            n = int(self.size_var.get())
        except ValueError:
            messagebox.showerror("Error", "Size must be a number.")
            return
        grid, _ = generate_puzzle(n, n)
        self.puzzle_var.set("")
        self.set_board(Board(grid), f"random_{n}x{n}")

    def draw_board(self):
        c = self.canvas
        c.delete("all")
        if self.board is None:
            return
        grid = self.board.grid
        rows, cols = self.board.rows, self.board.cols
        w, h = c.winfo_width(), c.winfo_height()
        size = max(10, min((w - 20) / cols, (h - 20) / rows))
        x0, y0 = (w - size * cols) / 2, (h - size * rows) / 2
        self.cell_size, self.origin = size, (x0, y0)

        lit = lit_cells(grid, self.bulbs)
        font = ("Arial", max(8, int(size * 0.4)), "bold")
        for r in range(rows):
            for col in range(cols):
                x, y = x0 + col * size, y0 + r * size
                cell = grid[r][col]
                if cell == WHITE:
                    if (r, col) in lit:
                        fill = CELL_LIT
                    elif self.show_unlit:
                        fill = CELL_UNLIT
                    else:
                        fill = CELL_WHITE
                    c.create_rectangle(x, y, x + size, y + size, fill=fill, outline=GRID_LINE)
                    if (r, col) in self.bulbs:
                        m = size * 0.2
                        c.create_oval(x + m, y + m, x + size - m, y + size - m,
                                      fill=BULB, outline=BULB_EDGE, width=2)
                else:
                    c.create_rectangle(x, y, x + size, y + size, fill=CELL_BLACK, outline=CELL_BLACK)
                    if cell.isdigit():
                        count = sum((r + dr, col + dc) in self.bulbs for dr, dc in DIRECTIONS)
                        color = "white"
                        if self.bulbs:
                            color = NUM_OK if count == int(cell) else NUM_BAD
                        c.create_text(x + size / 2, y + size / 2, text=cell, fill=color, font=font)

        self.title_label.configure(text=f"{self.name}   |   bulbs: {len(self.bulbs)}")

    def on_click(self, event):
        if self.board is None or self.running:
            return
        x0, y0 = self.origin
        col = int((event.x - x0) // self.cell_size)
        r = int((event.y - y0) // self.cell_size)
        if 0 <= r < self.board.rows and 0 <= col < self.board.cols and self.board.grid[r][col] == WHITE:
            self.bulbs ^= {(r, col)}
            self.show_unlit = False
            self.draw_board()

    def clear(self):
        if self.running:
            return
        self.bulbs = set()
        self.show_unlit = False
        self.draw_board()

    def clear_table(self):
        for item in self.table.get_children():
            self.table.delete(item)

    def read_params(self):
        p = {}
        for key in ("population_size", "generations", "elite_size", "seed"):
            p[key] = int(self.params[key].get())
        p["crossover_rate"] = float(self.params["crossover_rate"].get())
        mutation_text = self.params["mutation_rate"].get().strip().lower()
        if mutation_text in ("", "auto"):
            p["mutation_rate"] = None
        else:
            p["mutation_rate"] = float(mutation_text)
        for key in ("selection", "crossover", "mutation", "survivor"):
            p[key] = self.params[key].get()
        if p["population_size"] < 2 or p["generations"] < 1:
            raise ValueError("Population must be at least 2 and generations at least 1.")
        if not 0 <= p["crossover_rate"] <= 1:
            raise ValueError("Rates must be between 0 and 1.")
        if p["mutation_rate"] is not None and not 0 <= p["mutation_rate"] <= 1:
            raise ValueError("Rates must be between 0 and 1.")
        return p

    def read_memetic_params(self, params):
        try:
            rate = float(self.params["local_search_rate"].get())
        except ValueError:
            raise ValueError("Local search rate must be a number between 0 and 1.")
        if not 0 <= rate <= 1:
            raise ValueError("Local search rate must be a number between 0 and 1.")
        return {**params, "local_search_rate": rate}

    def solve(self):
        if self.running or self.board is None:
            return
        try:
            params = self.read_params()
            memetic_params = self.read_memetic_params(params)
        except ValueError as exc:
            messagebox.showerror("Settings", str(exc))
            return
        algo = self.algo_var.get()
        jobs = ["Backtracking", "Genetic", "Memetic"] if algo == "All" else [algo]
        self.run_seed = params["seed"]
        self.run_all = algo == "All"
        self.running = True
        self.solve_btn.configure(state="disabled")
        self.status.configure(text="Running...")
        self.write_result("Running...")
        threading.Thread(target=self.work,
                         args=(self.board, jobs, params, memetic_params),
                         daemon=True).start()

    def work(self, board, jobs, params, memetic_params):
        for algo in jobs:
            try:
                if algo == "Backtracking":
                    result = run_backtracking(board)
                elif algo == "Genetic":
                    result = run_genetic(board, **params)
                else:
                    result = run_memetic(board, **memetic_params)
                self.messages.put(("result", algo, result))
            except Exception as exc:
                self.messages.put(("error", algo, exc))
        self.messages.put(("done", None, None))

    def check_messages(self):
        while not self.messages.empty():
            kind, algo, data = self.messages.get()
            if kind == "result":
                self.show_result(algo, data)
            elif kind == "error":
                messagebox.showerror("Error", f"{algo}: {data}")
            else:
                self.running = False
                self.solve_btn.configure(state="normal")
                self.status.configure(text="Done.")
                if self.run_all:
                    self.tabs.select(2)
        self.root.after(100, self.check_messages)

    def show_result(self, algo, result):
        if result.solved:
            self.bulbs = set(result.solution)
        elif result.best_bulbs is not None:
            self.bulbs = set(result.best_bulbs)
        else:
            self.bulbs = set()
        self.show_unlit = not result.solved
        self.draw_board()

        unlit, conflicts, wrong = evaluate(self.board, self.bulbs)
        lines = [algo, "SOLVED" if result.solved else "NOT solved", "",
                 f"Time          : {result.execution_time:.3f} s"]
        if algo == "Backtracking":
            lines.append(f"States visited: {result.nodes}")
            lines.append(f"Backtracks    : {result.backtracks}")
        else:
            lines.append(f"Generations   : {result.generations}")
            lines.append(f"Best fitness  : {result.best_fitness:.4f}")
            lines.append(f"Best penalty  : {result.best_penalty:g}")
            if result.repairs is not None:
                lines.append(f"LS repairs    : {result.repairs}")
        lines += [f"Bulbs         : {len(self.bulbs)}",
                  f"Unlit cells   : {unlit}",
                  f"Conflicts     : {conflicts}",
                  f"Wrong numbers : {wrong}"]
        self.write_result("\n".join(lines))

        if algo == "Genetic":
            self.ga_plot.set_data(result.history, result.avg_history)
            self.tabs.select(0)
        elif algo == "Memetic":
            self.ma_plot.set_data(result.history, result.avg_history)
            self.tabs.select(1)

        seed_text = "-" if algo == "Backtracking" or self.run_seed is None else self.run_seed
        self.table.insert("", "end", values=(
            self.name, algo, "yes" if result.solved else "no",
            f"{result.execution_time:.3f}",
            "-" if result.generations is None else result.generations,
            "-" if result.best_penalty is None else f"{result.best_penalty:g}",
            seed_text))

    def write_result(self, text):
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", "end")
        self.result_text.insert("end", text)
        self.result_text.configure(state="disabled")


def main():
    sys.setrecursionlimit(20000)
    threading.stack_size(64 * 1024 * 1024)
    root = tk.Tk()
    AkariApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
