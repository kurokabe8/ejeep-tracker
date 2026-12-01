"""Tkinter graphical interface for Campus Transit at a Glance.

The UI is intentionally simple: pick a location and a walking budget, refresh
vehicle positions, and read a ranked list of stops with the walk/wait breakdown
that produced each recommendation.  No map toolkit or network dependency is
required, so the program runs anywhere Python's standard library is available.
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
        self.root.title("Campus Transit at a Glance - E-Jeep Stop Recommender")
        self.root.geometry("860x620")
        self.root.configure(bg=LIGHT)

        self.location = tk.StringVar(value="LibraryEntrance")
        self.budget = tk.IntVar(value=360)
        self.status = tk.StringVar(value="Ready. Click 'Refresh arrivals' to compute ETAs.")

        self._build_header()
        self._build_controls()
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
            text="Graph-based real-time e-jeep tracking and optimal stop recommendation",
            fg="#B9D7DE", bg=NAVY, font=("Segoe UI", 10),
        ).pack(anchor="w", padx=18, pady=(2, 10))

    def _build_controls(self) -> None:
        frame = ttk.LabelFrame(self.root, text=" Rider query ", padding=12)
        frame.pack(fill="x", padx=18, pady=(16, 8))

        ttk.Label(frame, text="Your location:").grid(row=0, column=0, sticky="w")
        locations = sorted({stop.walk_vertex for stop in self.system.stops})
        location_menu = ttk.Combobox(
            frame, textvariable=self.location, values=locations, state="readonly", width=24
        )
        location_menu.grid(row=0, column=1, padx=8, sticky="w")

        ttk.Label(frame, text="Walking budget (seconds):").grid(row=0, column=2, padx=(20, 0))
        ttk.Spinbox(
            frame, from_=60, to=1200, increment=30,
            textvariable=self.budget, width=8,
        ).grid(row=0, column=3, padx=8, sticky="w")

        ttk.Button(
            frame, text="Refresh arrivals", command=self.on_refresh
        ).grid(row=0, column=4, padx=(24, 6))

        action_bar = ttk.Frame(frame)
        action_bar.grid(row=1, column=0, columnspan=5, pady=(10, 0), sticky="w")
        ttk.Button(
            action_bar, text="Recommend stop", command=self.on_recommend
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            action_bar, text="Show worked example", command=self.on_example
        ).pack(side="left")

    def _build_results(self) -> None:
        frame = ttk.LabelFrame(self.root, text=" Recommended stops ", padding=12)
        frame.pack(fill="both", expand=True, padx=18, pady=8)

        columns = ("rank", "stop", "walk", "wait", "score", "vehicle")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        for column, heading, width in (
            ("rank", "#", 45),
            ("stop", "Stop", 120),
            ("walk", "Walk (s)", 100),
            ("wait", "Wait (s)", 100),
            ("score", "Score (s)", 110),
            ("vehicle", "Best vehicle", 150),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, anchor="center")
        self.tree.tag_configure("best", background="#DDF2F1")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.detail = tk.Label(
            frame, textvariable=self.status, anchor="w", justify="left",
            font=("Consolas", 10), bg=LIGHT,
        )
        self.detail.pack(fill="x", pady=(10, 0))

    def _build_footer(self) -> None:
        tk.Label(
            self.root,
            text="Alipis, Bartolo | MSYS 30 Final Project | heap + hash map + Dijkstra + merge sort + binary search",
            fg="#5C6B75", bg=LIGHT, font=("Segoe UI", 9),
        ).pack(side="bottom", pady=(0, 8))

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------
    def on_refresh(self) -> None:
        self.system.refresh_arrivals()
        self.status.set(
            f"Arrival table refreshed: {len(list(self.system.eta_table.items()))} "
            f"(vehicle, stop) ETAs computed with one Dijkstra sweep per vehicle."
        )

    def on_recommend(self) -> None:
        try:
            budget = float(self.budget.get())
        except (ValueError, tk.TclError):
            self.status.set("Invalid walking budget - enter a number of seconds.")
            return
        self.system.refresh_arrivals()
        results = self.system.recommend(self.location.get(), budget_seconds=budget)
        self._clear_tree()
        for index, rec in enumerate(results):
            self.tree.insert(
                "", "end",
                values=(
                    rec.rank, rec.stop_label, f"{rec.walk_seconds:.0f}",
                    f"{rec.wait_seconds:.0f}", f"{rec.score:.0f}", rec.best_vehicle,
                ),
                tags=("best",) if index == 0 else (),
            )
        if results:
            first = results[0]
            self.status.set(
                f"Best: {first.stop_label} (score {first.score:.0f}s = "
                f"walk {first.walk_seconds:.0f}s + wait {first.wait_seconds:.0f}s). "
                f"Ranked by stable merge sort; {len(self.system.vehicles)} vehicles compared."
            )
        else:
            self.status.set("No stop reachable within the walking budget.")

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
                values=(rank, f"Stop {label}", f"{w:.0f}", f"{e:.0f}",
                        f"{score:.0f}", "best vehicle"),
                tags=("best",) if rank == 1 else (),
            )
        self.status.set(
            "Worked example: B (200s) beats the nearer A (275s); D pruned by the 300s budget."
        )

    def _clear_tree(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)


def main() -> None:
    root = tk.Tk()
    TransitApp(root, build_system())
    root.mainloop()


if __name__ == "__main__":
    main()
