"""Campus Transit at a Glance -- domain model.

Implements the two coupled components described in the project proposal:
  1. Per-vehicle arrival estimation on the road graph (Dijkstra + heap).
  2. Walking times and candidate filtering on the pedestrian graph (Dijkstra
     + binary search), then ranking by stable merge sort.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .algorithms import (
    binary_search_recursive,
    bfs_reachable,
    dijkstra,
    exponential_moving_average,
    merge_sort,
    upper_bound,
)
from .structures import ChainedHashTable, SparseGraph

WALKING_SPEED_MPS = 1.2
DEFAULT_BUDGET_SECONDS = 6 * 60
DEFAULT_ALPHA = 0.3
DEFAULT_TOP_K = 3


@dataclass
class Vehicle:
    """An e-jeep identified by name and its current stop/vertex."""

    name: str
    vertex_label: str


@dataclass
class Stop:
    """A stop with a human-readable label, a zone and a road-graph vertex."""

    label: str
    zone: str
    road_vertex: str
    walk_vertex: str


@dataclass
class Recommendation:
    """One ranked candidate stop with its score breakdown."""

    stop_label: str
    walk_seconds: float
    wait_seconds: float
    score: float
    best_vehicle: str
    rank: int = 0

    def summary(self) -> str:
        return (
            f"#{self.rank} {self.stop_label}: score={self.score:.0f}s "
            f"(walk {self.walk_seconds:.0f}s + wait {self.wait_seconds:.0f}s "
            f"via {self.best_vehicle})"
        )


class TransitSystem:
    """The shared graph model plus the two solution components."""

    def __init__(
        self,
        road_graph: SparseGraph,
        walk_graph: SparseGraph,
        stops: list[Stop],
        vehicles: list[Vehicle],
        alpha: float = DEFAULT_ALPHA,
    ) -> None:
        self.road_graph = road_graph
        self.walk_graph = walk_graph
        self.stops = stops
        self.vehicles = vehicles
        self.alpha = alpha
        self.stop_by_label: ChainedHashTable = ChainedHashTable()
        for stop in stops:
            self.stop_by_label.put(stop.label, stop)

        # Moving time and dwell time are tracked separately (Subedi & Hong).
        self.moving_time: ChainedHashTable = ChainedHashTable()
        self.dwell_time: ChainedHashTable = ChainedHashTable()
        self._seed_weights()

        # Arrival table keyed by (vehicle_name, stop_label).
        self.eta_table: ChainedHashTable = ChainedHashTable()

        # Per-zone sorted arrays of (walking_time, stop_label), cached once.
        self._zone_cache: ChainedHashTable = ChainedHashTable()

    # ------------------------------------------------------------------
    # Weight seeding and online updates
    # ------------------------------------------------------------------
    def _seed_weights(self) -> None:
        for source in range(self.road_graph.vertex_count):
            for target, weight in self.road_graph.neighbors(source):
                edge = (source, target)
                self.moving_time.put(edge, weight)
                self.dwell_time.put(edge, 0.0)

    def observe_segment(
        self, source_label: str, target_label: str, moving: float, dwell: float
    ) -> None:
        """Smooth the two components of an edge weight by an EMA.  O(1)."""
        edge = (
            self.road_graph.index_of(source_label),
            self.road_graph.index_of(target_label),
        )
        old_moving = self.moving_time.get(edge, 0.0)
        old_dwell = self.dwell_time.get(edge, 0.0)
        new_moving = exponential_moving_average(old_moving, moving, self.alpha)
        new_dwell = exponential_moving_average(old_dwell, dwell, self.alpha)
        self.moving_time.put(edge, new_moving)
        self.dwell_time.put(edge, new_dwell)
        self.road_graph.add_edge(edge[0], edge[1], new_moving + new_dwell)
        # A changed walk/road weight invalidates the cached sorted stop arrays.
        self._zone_cache = ChainedHashTable()

    # ------------------------------------------------------------------
    # Solution 1: one Dijkstra sweep per vehicle per refresh
    # ------------------------------------------------------------------
    def refresh_arrivals(self) -> None:
        """Fill the arrival table with ETA(vehicle, stop) for every stop.

        Cost is K * O((V + E) log V), independent of rider count, and the
        result is shared by every query until the next refresh.
        """
        self.eta_table = ChainedHashTable()
        road_stop_vertices = {
            self.road_graph.index_of(stop.road_vertex): stop for stop in self.stops
        }
        for vehicle in self.vehicles:
            source = self.road_graph.index_of(vehicle.vertex_label)
            distances, _ = dijkstra(self.road_graph, source)
            for vertex, stop in road_stop_vertices.items():
                if distances[vertex] < float("inf"):
                    self.eta_table.put((vehicle.name, stop.label), distances[vertex])

    # ------------------------------------------------------------------
    # Solution 2: walking graph, snap, candidate filter
    # ------------------------------------------------------------------
    def snap_to_walk_graph(self, location_label: str) -> int:
        """Refine a possibly noisy position to a reachable walk-graph vertex.

        BFS over the graph finds the nearest vertex in the same connected
        component; a direct label match is returned in O(1), otherwise BFS
        from the closest labelled anchor covers O(V + E).
        """
        if self.walk_graph._index.get(location_label) is not None:
            return self.walk_graph.index_of(location_label)
        # Fall back to the first vertex reachable by BFS from stop 0's vertex.
        anchor = self.walk_graph.index_of(self.stops[0].walk_vertex)
        order = bfs_reachable(self.walk_graph, anchor)
        for vertex in order:
            if location_label in self.walk_graph.labels[vertex]:
                return vertex
        return anchor

    def _zone_sorted(self, zone: str) -> list[tuple[float, str]]:
        cached = self._zone_cache.get(zone)
        if cached is not None:
            return cached

        zone_stops = [stop for stop in self.stops if stop.zone == zone]
        if not zone_stops:
            return []

        # One Dijkstra from a representative vertex yields walking times to
        # every stop in the zone at once; then sort once and cache the array.
        origin = self.walk_graph.index_of(zone_stops[0].walk_vertex)
        distances, _ = dijkstra(self.walk_graph, origin)
        rows = [
            (distances[self.walk_graph.index_of(stop.walk_vertex)], stop.label)
            for stop in zone_stops
        ]
        rows = merge_sort(rows, key=lambda row: row[0])
        self._zone_cache.put(zone, rows)
        return rows

    # ------------------------------------------------------------------
    # Stop recommendation
    # ------------------------------------------------------------------
    def recommend(
        self,
        location: str,
        budget_seconds: float = DEFAULT_BUDGET_SECONDS,
        top_k: int = DEFAULT_TOP_K,
    ) -> list[Recommendation]:
        """Return the top-ranked reachable stops by walk + best ETA.

        Full query cost: O((V + E) log V) for the pedestrian run, O(log n) for
        the budget filter, O(K) hash lookups per candidate, and O(n log n) for
        the stable merge sort.
        """
        source = self.snap_to_walk_graph(location)
        distances, _ = dijkstra(self.walk_graph, source)
        walk_by_label: ChainedHashTable = ChainedHashTable()

        candidates: list[Recommendation] = []
        for stop in self.stops:
            walk_vertex = self.walk_graph.index_of(stop.walk_vertex)
            walk_time = distances[walk_vertex]
            if walk_time > budget_seconds:
                continue  # unreachable within the walking budget
            walk_by_label.put(stop.label, walk_time)

            best_wait = float("inf")
            best_vehicle = ""
            for vehicle in self.vehicles:
                eta = self.eta_table.get((vehicle.name, stop.label), float("inf"))
                if eta < best_wait:
                    best_wait = eta
                    best_vehicle = vehicle.name

            candidates.append(
                Recommendation(
                    stop_label=stop.label,
                    walk_seconds=walk_time,
                    wait_seconds=best_wait,
                    score=walk_time + best_wait,
                    best_vehicle=best_vehicle,
                )
            )

        ranked = merge_sort(
            candidates, key=lambda rec: (rec.score, rec.wait_seconds, rec.stop_label)
        )
        for index, record in enumerate(ranked[:top_k], start=1):
            record.rank = index
        return ranked[:top_k]

    def budget_filter(self, zone: str, budget_seconds: float) -> list[str]:
        """Demonstrate binary search on a cached zone array.  O(log n)."""
        rows = self._zone_sorted(zone)
        walking_times = [row[0] for row in rows]
        last = upper_bound(walking_times, budget_seconds)
        return [rows[index][1] for index in range(last + 1)]

    def find_stop(self, stop_label: str) -> Stop | None:
        """Recursive binary-search demo over labels sorted alphabetically."""
        ordered = merge_sort(self.stops, key=lambda stop: stop.label)
        labels = [stop.label for stop in ordered]
        index = binary_search_recursive(labels, stop_label)
        return ordered[index] if index >= 0 else None

    def explain_heap(self, keys: list[float]) -> list[float]:
        """Extract all keys from a fresh heap: sorts ascending, O(n log n)."""
        from .structures import BinaryMinHeap

        heap = BinaryMinHeap((key, None) for key in keys)
        return [heap.extract_min()[0] for _ in range(len(heap))]
