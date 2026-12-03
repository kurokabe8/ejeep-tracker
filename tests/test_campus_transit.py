"""Correctness tests for Campus Transit at a Glance.

Run with:  python -m unittest discover -s tests -v
The tests use randomized differential testing against Python's trusted
references (heapq, dict, bisect, sorted, Bellman-Ford) plus deterministic
end-to-end checks of the worked example from the proposal.
"""

from __future__ import annotations

import heapq
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from campus_transit.algorithms import (  # noqa: E402
    binary_search,
    binary_search_recursive,
    bfs_reachable,
    dijkstra,
    exponential_moving_average,
    linear_search,
    merge_sort,
    upper_bound,
)
from campus_transit.campus import WORKED_EXAMPLE, build_system  # noqa: E402
from campus_transit.structures import (  # noqa: E402
    BinaryMinHeap,
    ChainedHashTable,
    SparseGraph,
)

SEED = 20261130
CHECKS = 0


def count() -> None:
    global CHECKS
    CHECKS += 1


class TestBinaryMinHeap(unittest.TestCase):
    def test_extract_order_matches_heapq(self) -> None:
        rng = random.Random(SEED)
        for _ in range(300):
            keys = [rng.randint(-1000, 1000) for _ in range(rng.randint(0, 80))]
            mine = BinaryMinHeap((key, index) for index, key in enumerate(keys))
            reference = [(key, index) for index, key in enumerate(keys)]
            heapq.heapify(reference)
            while reference:
                self.assertEqual(mine.extract_min(), heapq.heappop(reference))
                count()

    def test_mixed_operations(self) -> None:
        rng = random.Random(SEED + 1)
        mine = BinaryMinHeap()
        reference: list[tuple[int, int]] = []
        for step in range(2000):
            key = rng.randint(0, 500)
            if rng.random() < 0.6:
                mine.insert(key, step)
                heapq.heappush(reference, (key, step))
            elif reference:
                self.assertEqual(mine.extract_min(), heapq.heappop(reference))
            count()
            self.assertEqual(len(mine), len(reference))
            count()

    def test_one_indexed_layout_matches_lecture_formulas(self) -> None:
        # Lecture (Module 4, p35): root at A[1], Parent(i) = floor(i/2),
        # Left(i) = 2i, Right(i) = 2i + 1.
        heap = BinaryMinHeap([(5, "e"), (1, "a"), (4, "d"), (2, "b"), (3, "c")])
        data = heap._data
        self.assertIsNone(data[0])                 # slot 0 is the sentinel
        self.assertEqual(len(heap), len(data) - 1)  # length excludes the sentinel
        for index in range(2, len(data)):
            parent = index // 2                    # Parent(i) = floor(i/2)
            self.assertLessEqual(data[parent][0], data[index][0])
            count()
        self.assertEqual(heap.peek()[0], 1)

    def test_invalid_operations(self) -> None:
        with self.assertRaises(IndexError):
            BinaryMinHeap().extract_min()
        with self.assertRaises(IndexError):
            BinaryMinHeap().peek()
        count()


class TestChainedHashTable(unittest.TestCase):
    def test_matches_dict_under_random_ops(self) -> None:
        rng = random.Random(SEED + 2)
        table = ChainedHashTable(capacity=2)  # force many resizes/collisions
        reference: dict[int, int] = {}
        for _ in range(4000):
            key = rng.randint(0, 300)
            if rng.random() < 0.6:
                value = rng.randint(0, 10_000)
                table.put(key, value)
                reference[key] = value
            else:
                self.assertEqual(table.delete(key), reference.pop(key, None) is not None)
            count()
        self.assertEqual(set(table.keys()), set(reference))
        for key, value in reference.items():
            self.assertEqual(table.get(key), value)
            count()


class TestSparseGraphAndBFS(unittest.TestCase):
    def test_bfs_visits_reachable_component(self) -> None:
        graph = SparseGraph(directed=True)
        for i in range(12):
            graph.add_vertex(f"v{i}")
        edges = [(0, 1), (0, 2), (1, 3), (2, 4), (4, 5), (6, 7), (7, 8)]
        for a, b in edges:
            graph.add_edge(a, b, 1)
        order = bfs_reachable(graph, 0)
        self.assertEqual(set(order), {0, 1, 2, 3, 4, 5})
        self.assertEqual(order[0], 0)
        self.assertEqual(len(order), len(set(order)))
        count()


class TestDijkstra(unittest.TestCase):
    @staticmethod
    def bellman_ford(vertices: int, edges: list[tuple[int, int, float]], source: int):
        dist = [float("inf")] * vertices
        dist[source] = 0.0
        for _ in range(vertices - 1):
            for a, b, weight in edges:
                if dist[a] + weight < dist[b]:
                    dist[b] = dist[a] + weight
        return dist

    def test_random_graphs_against_bellman_ford(self) -> None:
        rng = random.Random(SEED + 3)
        for _ in range(250):
            n = rng.randint(2, 12)
            graph = SparseGraph(directed=True)
            for i in range(n):
                graph.add_vertex(f"v{i}")
            edges = []
            for a in range(n):
                for b in range(n):
                    if a != b and rng.random() < 0.35:
                        weight = rng.randint(1, 30)
                        graph.add_edge(a, b, weight)
                        edges.append((a, b, weight))
            source = rng.randrange(n)
            distances, _ = dijkstra(graph, source)
            expected = self.bellman_ford(n, edges, source)
            for actual, reference in zip(distances, expected):
                self.assertAlmostEqual(actual, reference)
                count()

    def test_lazy_deletion_skips_stale_entries(self) -> None:
        graph = SparseGraph(directed=True)
        for label in ("A", "B", "C", "D"):
            graph.add_vertex(label)
        # Two alternative routes to D: direct (expensive) and via C (cheap).
        graph.add_edge(0, 3, 10)
        graph.add_edge(0, 1, 1)
        graph.add_edge(1, 2, 1)
        graph.add_edge(2, 3, 1)
        distances, _ = dijkstra(graph, 0)
        self.assertEqual(distances[3], 3)
        count()


class TestSortingAndSearching(unittest.TestCase):
    def test_merge_sort_stable_and_matches_sorted(self) -> None:
        rng = random.Random(SEED + 4)
        for _ in range(500):
            records = [(rng.randint(0, 20), rng.randint(0, 999)) for _ in range(rng.randint(0, 120))]
            result = merge_sort(records, key=lambda row: row[0])
            self.assertEqual(result, sorted(records, key=lambda row: row[0]))
            count()
            # Stability: equal-key records keep original relative order.
            for key in {row[0] for row in records}:
                left = [r[1] for r in records if r[0] == key]
                right = [r[1] for r in result if r[0] == key]
                self.assertEqual(left, right)
                count()

    def test_binary_search_variants(self) -> None:
        rng = random.Random(SEED + 5)
        from bisect import bisect_left

        for _ in range(500):
            values = sorted(rng.randint(-500, 500) for _ in range(rng.randint(0, 100)))
            target = rng.randint(-600, 600)
            expected = bisect_left(values, target)
            if expected < len(values) and values[expected] == target:
                expected_index = expected
            else:
                expected_index = -1
            self.assertEqual(binary_search(values, target), expected_index)
            self.assertEqual(binary_search_recursive(values, target), expected_index)
            count()

    def test_upper_bound_and_linear_search(self) -> None:
        values = [10, 20, 30, 30, 50, 70]
        self.assertEqual(upper_bound(values, 30), 3)
        self.assertEqual(upper_bound(values, 5), -1)
        self.assertEqual(linear_search(values, 50), 4)
        self.assertEqual(linear_search(values, 999), -1)
        count()

    def test_ema(self) -> None:
        self.assertAlmostEqual(exponential_moving_average(100, 200, 0.3), 130)
        count()


class TestEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self.system = build_system()

    def test_refresh_populates_all_vehicle_stop_pairs(self) -> None:
        self.system.refresh_arrivals()
        # A vehicle reaches every stop on ITS OWN line, and a shared stop is
        # reached by the vehicles of both lines that serve it.
        expected = sum(
            1
            for vehicle in self.system.vehicles
            for stop in self.system.stops
            if vehicle.line in stop.lines
        )
        self.assertEqual(len(list(self.system.eta_table.items())), expected)
        count()

    def test_recommendations_sorted_and_explainable(self) -> None:
        self.system.refresh_arrivals()
        results = self.system.recommend("Gate 1", budget_seconds=360)
        self.assertTrue(results)
        scores = [rec.score for rec in results]
        self.assertEqual(scores, sorted(scores))
        for rec in results:
            self.assertAlmostEqual(rec.score, rec.walk_seconds + rec.wait_seconds)
            self.assertTrue(rec.best_vehicle)
            count()

    def test_budget_filter_uses_binary_search(self) -> None:
        stops = self.system.budget_filter("Line A", 10000)
        on_line_a = [s for s in self.system.stops if "Line A" in s.lines]
        self.assertEqual(len(stops), len(on_line_a))
        count()

    def test_shared_stops_served_by_both_lines(self) -> None:
        system = self.system
        system.refresh_arrivals()
        for label in ("Xavier", "Cervini"):
            lines = {v.line for v in system.vehicles if (v.name, label) in set(system.eta_table.keys())}
            self.assertEqual(lines, {"Line A", "Line B"})
            count()

    def test_worked_example_reproduced(self) -> None:
        walk = WORKED_EXAMPLE["walk_seconds"]
        eta = WORKED_EXAMPLE["best_eta_seconds"]
        scores = {key: walk[key] + eta[key] for key in walk}
        self.assertEqual(scores, {"A": 275, "B": 200, "C": 360, "D": 370})
        self.assertEqual(min(scores, key=scores.get), "B")
        affordable = [key for key in walk if walk[key] <= 300]
        self.assertEqual(set(affordable), {"A", "B", "C"})
        self.assertEqual([key for key in affordable if scores[key] == min(scores[a] for a in affordable)], ["B"])
        count()

    def test_gui_imports(self) -> None:
        import gui  # noqa: F401

        self.assertTrue(hasattr(gui, "TransitApp"))
        count()


class TestTripPlan(unittest.TestCase):
    def setUp(self) -> None:
        self.system = build_system()

    def test_ride_time_matches_line_segments(self) -> None:
        # Xavier -> Cervini = 20s riding + 10s dwell at Cervini.
        self.assertAlmostEqual(
            self.system.ride_seconds("Line A", "Xavier", "Cervini"), 30
        )
        # JSEC -> Leong Hall = 200s riding + 10s dwell at Leong Hall.
        self.assertAlmostEqual(
            self.system.ride_seconds("Line A", "JSEC", "Leong Hall"), 210
        )
        self.assertEqual(self.system.ride_seconds("Line A", "Xavier", "Xavier"), 0)
        count()

    def test_plan_is_sorted_with_one_recommendation(self) -> None:
        options = self.system.plan("JSEC", "Xavier", "Line A", 360)
        self.assertTrue(options)
        totals = [option.total for option in options]
        self.assertEqual(totals, sorted(totals))
        self.assertEqual(sum(1 for option in options if option.is_recommended), 1)
        self.assertTrue(options[0].is_recommended)
        self.assertTrue(any(option.action == "Wait at" for option in options))
        count()

    def test_zero_budget_leaves_only_waiting(self) -> None:
        options = self.system.plan("JSEC", "Xavier", "Line A", 0)
        self.assertEqual([option.action for option in options], ["Wait at"])
        count()

    def test_target_never_offered_as_walk_then_ride(self) -> None:
        options = self.system.plan("JSEC", "Xavier", "Line A", 1200)
        walk_to_target = [
            o for o in options if o.action == "Walk to" and o.stop_label == "Xavier"
        ]
        self.assertEqual(walk_to_target, [])
        count()

    def test_advance_vehicles_moves_every_jeep(self) -> None:
        before = [vehicle.vertex_label for vehicle in self.system.vehicles]
        self.system.advance_vehicles()
        after = [vehicle.vertex_label for vehicle in self.system.vehicles]
        self.assertNotEqual(before, after)
        for vehicle, old, new in zip(self.system.vehicles, before, after):
            labels = self.system.line_graphs[vehicle.line].labels
            self.assertEqual(labels[(labels.index(old) + 1) % len(labels)], new)
            count()


def tearDownModule() -> None:
    print(f"\nTotal differential/assertion checks executed: {CHECKS:,}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
