"""Tkinter graphical interface for Campus Transit at a Glance.

The rider picks a line, an origin stop and a target stop.  The app then lists
every way to reach the target - wait where you are, walk to another stop and
board there, or walk all the way - and recommends the fastest, with the
walk/wait/ride breakdown that produced the answer.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from campus_transit.campus import WORKED_EXAMPLE, build_system
from campus_transit.model import TransitSystem

NAVY = "#0F2A47"
TEAL = "#0E7C86"
LIGHT = "#F2F6F8"


class TransitApp:
    def __init__(self, root: tk.Tk, system: TransitSystem) -> None:
        self.root = root
        self.system = system
        self.root.title("Campus Transit at a Glance - E-Jeep Tracker")
        self.root.geometry("1120x700")
        self.root.configure(bg=LIGHT)

        self.line = tk.StringVar(value="Line A")
        self.location = tk.StringVar(value="Xavier")
        self.target = tk.StringVar(value="Cervini")
        self.budget = tk.IntVar(value=600)
        self.status = tk.StringVar(
            value="Pick a line, your stop and a target, then click 'Find best option'."
        )
        self.banner = tk.StringVar(value="No query yet.")

        self._build_header()
        self._build_controls()
        self._build_banner()
        self._build_results()
        self._build_footer()

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=NAVY, height=70)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Campus Transit at a Glance",
            fg="white", bg=NAVY,
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w", padx=18, pady=(12, 0))
        tk.Label(
            header,
            text="Should you wait for the next jeep, or walk?",
            fg="#B9D7DE", bg=NAVY, font=("Segoe UI", 10),
        ).pack(anchor="w", padx=18, pady=(2, 10))

    def _build_controls(self) -> None:
        frame = ttk.LabelFrame(self.root, text=" Trip ", padding=12)
        frame.pack(fill="x", padx=18, pady=(14, 8))

        ttk.Label(frame, text="Line:").grid(row=0, column=0, sticky="w")
        line_menu = ttk.Combobox(
            frame, textvariable=self.line,
            values=["Line A", "Line B"], state="readonly", width=9,
        )
        line_menu.grid(row=0, column=1, padx=8, sticky="w")
        line_menu.bind("<<ComboboxSelected>>", self._on_line_change)

        ttk.Label(frame, text="Your stop:").grid(row=0, column=2, padx=(18, 0), sticky="w")
        self.location_menu = ttk.Combobox(
            frame, textvariable=self.location,
            values=self._locations_for_line(self.line.get()),
            state="readonly", width=18,
        )
        self.location_menu.grid(row=0, column=3, padx=8, sticky="w")

        ttk.Label(frame, text="Target:").grid(row=0, column=4, padx=(18, 0), sticky="w")
        self.target_menu = ttk.Combobox(
            frame, textvariable=self.target,
            values=self._locations_for_line(self.line.get()),
            state="readonly", width=18,
        )
        self.target_menu.grid(row=0, column=5, padx=8, sticky="w")

        ttk.Label(frame, text="Max walk (s):").grid(row=0, column=6, padx=(18, 0), sticky="w")
        ttk.Spinbox(
            frame, from_=0, to=1800, increment=30,
            textvariable=self.budget, width=6,
        ).grid(row=0, column=7, padx=8, sticky="w")

        action_bar = ttk.Frame(frame)
        action_bar.grid(row=1, column=0, columnspan=8, pady=(10, 0), sticky="w")
        ttk.Button(
            action_bar, text="Find best option", command=self.on_plan
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            action_bar, text="Advance jeeps", command=self.on_advance
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            action_bar, text="Worked example", command=self.on_example
        ).pack(side="left")

    def _locations_for_line(self, line: str) -> list[str]:
        """Stops served by the selected line (shared stops appear in both)."""
        return [stop.label for stop in self.system.stops if line in stop.lines]

    def _on_line_change(self, _event=None) -> None:
        stops = self._locations_for_line(self.line.get())
        self.location_menu.configure(values=stops)
        self.target_menu.configure(values=stops)
        if self.location.get() not in stops:
            self.location.set(stops[0])
        if self.target.get() not in stops or self.target.get() == self.location.get():
            self.target.set(stops[-1])

    def _build_banner(self) -> None:
        self.banner_label = tk.Label(
            self.root, textvariable=self.banner, bg=TEAL, fg="white",
            font=("Segoe UI", 12, "bold"), anchor="w", justify="left",
            padx=14, pady=10, wraplength=1040,
        )
        self.banner_label.pack(fill="x", padx=18, pady=(4, 8))

    def _build_results(self) -> None:
        frame = ttk.LabelFrame(self.root, text=" All options, fastest first ", padding=12)
        frame.pack(fill="both", expand=True, padx=18, pady=8)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        columns = ("rank", "action", "stop", "walk", "wait", "ride", "total", "vehicle")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", height=11)
        for column, heading, width in (
            ("rank", "#", 40),
            ("action", "Action", 105),
            ("stop", "Stop", 130),
            ("walk", "Walk (s)", 85),
            ("wait", "Wait (s)", 85),
            ("ride", "Ride (s)", 85),
            ("total", "Total (s)", 85),
            ("vehicle", "Jeep", 105),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, anchor="center", stretch=True)
        self.tree.tag_configure("best", background="#DDF2F1")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        self.detail = tk.Label(
            frame, textvariable=self.status, anchor="w", justify="left",
            font=("Consolas", 9), bg=LIGHT, wraplength=1040,
        )
        self.detail.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))

    def _build_footer(self) -> None:
        tk.Label(
            self.root,
            text="Alipis, Bartolo | MSYS 30 | heap - hash map - Dijkstra - BFS - merge sort - binary search",
            fg="#5C6B75", bg=LIGHT, font=("Segoe UI", 9),
        ).pack(side="bottom", pady=(0, 6))

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------
    def on_plan(self) -> None:
        origin = self.location.get()
        target = self.target.get()
        line = self.line.get()
        if origin == target:
            self.banner.set("Your stop and target are the same - pick a different target.")
            self.status.set("No trip to plan.")
            return
        try:
            budget = float(self.budget.get())
        except (ValueError, tk.TclError):
            self.banner.set("Invalid maximum walking time.")
            return

        options = self.system.plan(origin, target, line, budget_seconds=budget)
        self._clear_tree()
        if not options:
            self.banner.set("No route found within the walking budget.")
            self.status.set("Increase the max walk time or choose another target.")
            return

        for index, option in enumerate(options):
            self.tree.insert(
                "", "end",
                values=(
                    index + 1, option.action, option.stop_label,
                    f"{option.walk_seconds:.0f}", f"{option.wait_seconds:.0f}",
                    f"{option.ride_seconds:.0f}", f"{option.total:.0f}",
                    option.best_vehicle or "-",
                ),
                tags=("best",) if index == 0 else (),
            )

        best = options[0]
        waiting = next((o for o in options if o.action == "Wait at"), None)
        if best.action == "Wait at":
            text = (
                f"STAY at {origin} - about {best.total:.0f}s "
                f"(wait {best.wait_seconds:.0f}s + ride {best.ride_seconds:.0f}s)"
            )
        elif best.action == "Walk directly to":
            text = f"WALK straight to {target} - {best.total:.0f}s (skip the jeep)"
        else:
            text = (
                f"WALK to {best.stop_label} - about {best.total:.0f}s "
                f"(walk {best.walk_seconds:.0f}s + wait {best.wait_seconds:.0f}s "
                f"+ ride {best.ride_seconds:.0f}s)"
            )
            if waiting and waiting.total - best.total >= 1:
                text += f"   saves {waiting.total - best.total:.0f}s vs waiting at {origin}"
        self.banner.set(text)

        self.status.set(
            f"{origin} -> {target} on {line}. {len(options)} options ranked by stable "
            f"merge sort; walk times from one Dijkstra sweep, ride times from one "
            f"reverse-graph Dijkstra, {len(self.system.vehicles)} jeeps compared via hash lookups."
        )

    def on_advance(self) -> None:
        self.system.advance_vehicles()
        self.on_plan()

    def on_example(self) -> None:
        self._clear_tree()
        walk = WORKED_EXAMPLE["walk_seconds"]
        eta = WORKED_EXAMPLE["best_eta_seconds"]
        budget = WORKED_EXAMPLE["budget_seconds"]
        rows = [
            (label, walk[label], eta[label], walk[label] + eta[label])
            for label in ("A", "B", "C", "D")
            if walk[label] <= budget
        ]
        rows.sort(key=lambda row: row[3])
        for rank, (label, w, e, score) in enumerate(rows, start=1):
            self.tree.insert(
                "", "end",
                values=(rank, "Walk to", f"Stop {label}", f"{w:.0f}", f"{e:.0f}",
                        "-", f"{score:.0f}", "-"),
                tags=("best",) if rank == 1 else (),
            )
        self.banner.set(
            "Worked example (from the proposal): B (200s) beats the nearer A (275s); "
            "D is pruned by the 300s budget."
        )
        self.status.set("Illustrative times from the project proposal, not the live campus graph.")

    def _clear_tree(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)


def main() -> None:
    root = tk.Tk()
    TransitApp(root, build_system())
    root.mainloop()


if __name__ == "__main__":
    main()
