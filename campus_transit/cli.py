"""Command-line demonstration of the e-jeep tracker and stop recommender."""

from __future__ import annotations

import sys

from .campus import WORKED_EXAMPLE, build_system
from .model import TransitSystem
from .structures import BinaryMinHeap


def print_section(title: str) -> None:
    print("\n" + "=" * 68)
    print(title)
    print("=" * 68)


def print_worked_example() -> None:
    """Reproduce the illustrative example from the proposal exactly."""
    walk = WORKED_EXAMPLE["walk_seconds"]
    eta = WORKED_EXAMPLE["best_eta_seconds"]
    rows = [
        (label, walk[label], eta[label], walk[label] + eta[label])
        for label in ("A", "B", "C", "D")
    ]
    affordable = [row for row in rows if row[1] <= WORKED_EXAMPLE["budget_seconds"]]
    affordable.sort(key=lambda row: row[3])
    print(f"Rider at the {WORKED_EXAMPLE['rider_location']} "
          f"(budget {WORKED_EXAMPLE['budget_seconds']} s)\n")
    print(f"{'Stop':<6}{'Walk':>8}{'Wait':>8}{'Score':>9}   Status")
    for label, w, e, score in rows:
        status = "pruned (over budget)" if w > WORKED_EXAMPLE["budget_seconds"] else "candidate"
        print(f"{label:<6}{w:>8.0f}{e:>8.0f}{score:>9.0f}   {status}")
    print("\nRanked result (walk + wait):")
    for rank, (label, w, e, score) in enumerate(affordable, start=1):
        print(f"  #{rank} Stop {label}: {score:.0f}s = {w:.0f}s walk + {e:.0f}s wait")
    print("  -> The nearest stop (A) is NOT the best; B wins with the shortest wait.")


def print_recommendations(system: TransitSystem, location: str, budget: float) -> None:
    system.refresh_arrivals()
    results = system.recommend(location, budget_seconds=budget)
    print(f"\nLocation: {location}  |  walking budget: {budget:.0f} s")
    if not results:
        print("  No stop is reachable within the walking budget.")
        return
    for rec in results:
        print("  " + rec.summary())


def print_structures_demo() -> None:
    heap = BinaryMinHeap([(5, "e"), (1, "a"), (4, "d"), (2, "b"), (3, "c")])
    extracted = [heap.extract_min()[1] for _ in range(len(heap))]
    print("Binary min-heap extract order:", " -> ".join(extracted))
    print("(build via heapify O(n); each extract-min O(log n))")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    system = build_system()

    print_section("CAMPUS TRANSIT AT A GLANCE -- CLI DEMO")
    print("Prototype e-jeep tracking and optimal stop recommendation")
    print("Alipis, Bartolo -- MSYS 30 Final Project\n")

    print_section("1. DATA STRUCTURE DEMO")
    print_structures_demo()

    print_section("2. WORKED EXAMPLE (from project proposal)")
    print_worked_example()

    print_section("3. WAIT-VS-WALK TRIP PLAN (illustrative campus network)")
    for line, graph in system.line_graphs.items():
        print(f"{line}: {graph.vertex_count} stops, {graph.edge_count} road edges")
    print("Walk vertices:", system.walk_graph.vertex_count,
          "| Walk edges:", system.walk_graph.edge_count)
    for line, origin, target in (
        ("Line A", "JSEC", "Xavier"),
        ("Line B", "Arete", "Bellarmine"),
    ):
        options = system.plan(origin, target, line, 6 * 60)
        print(f"\n{line}: {origin} -> {target} (budget 360 s)")
        for rank, option in enumerate(options[:4], start=1):
            marker = "  <-- recommended" if rank == 1 else ""
            print(f"  #{rank} {option.summary()}{marker}")
    print("\nAdvancing every jeep one stop changes these numbers:")
    system.advance_vehicles()
    options = system.plan("JSEC", "Xavier", "Line A", 6 * 60)
    for rank, option in enumerate(options[:3], start=1):
        print(f"  #{rank} {option.summary()}")

    print_section("4. BINARY-SEARCH BUDGET FILTER (Line A)")
    affordable = system.budget_filter("Line A", 200)
    print("Line A stops within 200 s of the first stop:", ", ".join(affordable))

    print("\nTip: run `python gui.py` for the graphical interface.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
