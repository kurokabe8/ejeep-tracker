"""Campus Transit at a Glance -- domain model.

Implements the two coupled components described in the project proposal:
  1. Per-vehicle arrival estimation on a line's road graph (Dijkstra + heap).
  2. Walking times and candidate filtering on the pedestrian graph (Dijkstra
     + binary search), then ranking by stable merge sort.

The fleet runs several lines (Line A, Line B).  Each line is its own directed
cycle, and a stop may be served by more than one line (Xavier and Cervini are
shared).  A vehicle's Dijkstra sweep runs over its own line only, so a jeep on
Line A never pretends to reach a Line B-only stop.
"""

from __future__ import annotations

from dataclasses import dataclass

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
    """An e-jeep identified by name, the line it runs, and its current stop."""

    name: str
    line: str
    vertex_label: str


@dataclass
class Stop:
    """A stop label and the line(s) that serve it."""

    label: str
    lines: tuple[str, ...]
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


@dataclass
class TripOption:
    """One way to reach the target: wait, walk to a stop, or walk all the way.

    ``total = walk + wait + ride`` and the smallest total is the recommended
    course of action.
    """

    action: str          # "Wait at", "Walk to", or "Walk directly to"
    stop_label: str      # where the rider boards (or the destination)
    walk_seconds: float
    wait_seconds: float
    ride_seconds: float
    total: float
    best_vehicle: str
    is_recommended: bool = False

    def summary(self) -> str:
        parts = []
        if self.walk_seconds:
            parts.append(f"walk {self.walk_seconds:.0f}s")
        if self.wait_seconds:
            parts.append(f"wait {self.wait_seconds:.0f}s")
        if self.ride_seconds:
            parts.append(f"ride {self.ride_seconds:.0f}s")
        breakdown = " + ".join(parts) if parts else "0s"
        return f"{self.action} {self.stop_label}: {self.total:.0f}s ({breakdown})"


class TransitSystem:
    """The shared graph model plus the two solution components."""

    def __init__(
        self,
        line_graphs: dict[str, SparseGraph],
        walk_graph: SparseGraph,
        stops: list[Stop],
        vehicles: list[Vehicle],
        alpha: float = DEFAULT_ALPHA,
    ) -> None:
        self.line_graphs = line_graphs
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

        # Per-line sorted arrays of (walking_time, stop_label), cached once.
        self._zone_cache: ChainedHashTable = ChainedHashTable()

        # Reversed line graphs so ride time to a target is one Dijkstra sweep.
        self._reverse_cache: ChainedHashTable = ChainedHashTable()

    # ------------------------------------------------------------------
    # Weight seeding and online updates
    # ------------------------------------------------------------------
    def _seed_weights(self) -> None:
        for line, graph in self.line_graphs.items():
            for source in range(graph.vertex_count):
                for target, weight in graph.neighbors(source):
                    edge = (line, source, target)
                    self.moving_time.put(edge, weight)
                    self.dwell_time.put(edge, 0.0)

    def observe_segment(
        self,
        line: str,
        source_label: str,
        target_label: str,
        moving: float,
        dwell: float,
    ) -> None:
        """Smooth the two components of an edge weight by an EMA.  O(1)."""
        graph = self.line_graphs[line]
        edge = (line, graph.index_of(source_label), graph.index_of(target_label))
        old_moving = self.moving_time.get(edge, 0.0)
        old_dwell = self.dwell_time.get(edge, 0.0)
        new_moving = exponential_moving_average(old_moving, moving, self.alpha)
        new_dwell = exponential_moving_average(old_dwell, dwell, self.alpha)
        self.moving_time.put(edge, new_moving)
        self.dwell_time.put(edge, new_dwell)
        graph.add_edge(edge[1], edge[2], new_moving + new_dwell)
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
        for vehicle in self.vehicles:
            graph = self.line_graphs[vehicle.line]
            source = graph.index_of(vehicle.vertex_label)
            distances, _ = dijkstra(graph, source)
            for stop in self.stops:
                if vehicle.line not in stop.lines:
                    continue
                vertex = graph.index_of(stop.label)
                if distances[vertex] < float("inf"):
                    self.eta_table.put(
                        (vehicle.name, stop.label), distances[vertex]
                    )

    # ------------------------------------------------------------------
    # Solution 2: walking graph, snap, candidate filter
    # ------------------------------------------------------------------
    def snap_to_walk_graph(self, location_label: str) -> int:
        """Resolve a rider's location to a walk-graph vertex.

        A stop label maps to its walkway vertex in O(1); an unknown label is
        refined by BFS to the nearest reachable labelled vertex, O(V + E).
        """
        stop = self.stop_by_label.get(location_label)
        if stop is not None:
            return self.walk_graph.index_of(stop.walk_vertex)
        if self.walk_graph._index.get(location_label) is not None:
            return self.walk_graph.index_of(location_label)
        anchor = self.walk_graph.index_of(self.stops[0].walk_vertex)
        for vertex in bfs_reachable(self.walk_graph, anchor):
            if location_label in self.walk_graph.labels[vertex]:
                return vertex
        return anchor

    def _zone_sorted(self, zone: str) -> list[tuple[float, str]]:
        cached = self._zone_cache.get(zone)
        if cached is not None:
            return cached

        zone_stops = [stop for stop in self.stops if zone in stop.lines]
        if not zone_stops:
            return []

        # One Dijkstra from a representative vertex yields walking times to
        # every stop on the line at once; then sort once and cache the array.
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

        candidates: list[Recommendation] = []
        for stop in self.stops:
            walk_vertex = self.walk_graph.index_of(stop.walk_vertex)
            walk_time = distances[walk_vertex]
            if walk_time > budget_seconds:
                continue  # unreachable within the walking budget

            best_wait = float("inf")
            best_vehicle = ""
            for vehicle in self.vehicles:
                eta = self.eta_table.get((vehicle.name, stop.label), float("inf"))
                if eta < best_wait:
                    best_wait = eta
                    best_vehicle = vehicle.name

            if best_wait == float("inf"):
                continue  # no vehicle on any line serves this stop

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
        """Demonstrate binary search on a cached per-line array.  O(log n)."""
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

    # ------------------------------------------------------------------
    # Wait-vs-walk trip planning (origin stop + target stop)
    # ------------------------------------------------------------------
    def advance_vehicles(self) -> None:
        """Move every jeep one stop forward on its line (tracker simulation)."""
        for vehicle in self.vehicles:
            labels = self.line_graphs[vehicle.line].labels
            current = labels.index(vehicle.vertex_label)
            vehicle.vertex_label = labels[(current + 1) % len(labels)]

    def _reverse_graph(self, line: str) -> SparseGraph:
        """Lazily build and cache the reversed line graph.

        One Dijkstra from the target on the reversed graph yields the ride time
        from *every* stop to the target, which is O((V+E) log V) once instead
        of one sweep per candidate stop.
        """
        graph = self.line_graphs[line]
        cached = self._reverse_cache.get(line)
        if cached is not None:
            return cached
        reverse = SparseGraph(directed=True)
        for label in graph.labels:
            reverse.add_vertex(label)
        for source in range(graph.vertex_count):
            for target, weight in graph.neighbors(source):
                reverse.add_edge(target, source, weight)
        self._reverse_cache.put(line, reverse)
        return reverse

    def ride_seconds(self, line: str, source: str, target: str) -> float:
        """Ride time from ``source`` to ``target`` along one line. O((V+E)logV)."""
        if source == target:
            return 0.0
        reverse = self._reverse_graph(line)
        distances, _ = dijkstra(reverse, reverse.index_of(target))
        return distances[reverse.index_of(source)]

    def _best_wait(self, stop_label: str, line: str) -> tuple[float, str]:
        best_wait = float("inf")
        best_vehicle = ""
        for vehicle in self.vehicles:
            if vehicle.line != line:
                continue
            eta = self.eta_table.get((vehicle.name, stop_label), float("inf"))
            if eta < best_wait:
                best_wait = eta
                best_vehicle = vehicle.name
        return best_wait, best_vehicle

    def plan(
        self,
        origin: str,
        target: str,
        line: str,
        budget_seconds: float = DEFAULT_BUDGET_SECONDS,
    ) -> list[TripOption]:
        """Enumerate every way to reach ``target`` and rank them by total time.

        Each option is walk + wait + ride:
          * "Wait at" the origin stop (walk = 0), then ride;
          * "Walk to" another stop on the line, wait there, then ride;
          * "Walk directly to" the target, skipping the jeep entirely.

        Candidate stops are pruned to the walking budget with a binary search
        over the sorted walking times, then the survivors are ranked with a
        stable merge sort.  Cost: O((V+E) log V) per Dijkstra plus O(n log n).
        """
        if origin not in self.line_graphs[line].labels:
            raise ValueError(f"{origin!r} is not on {line}")
        if target not in self.line_graphs[line].labels:
            raise ValueError(f"{target!r} is not on {line}")

        self.refresh_arrivals()

        walk_index = self.walk_graph.index_of(self.stop_by_label.get(origin).walk_vertex)
        walk_distances, _ = dijkstra(self.walk_graph, walk_index)

        line_stops = [stop for stop in self.stops if line in stop.lines]

        # Binary search the budget over walking times sorted by merge sort.
        rows = merge_sort(
            [(walk_distances[self.walk_graph.index_of(s.walk_vertex)], s) for s in line_stops],
            key=lambda row: row[0],
        )
        times = [row[0] for row in rows]
        cutoff = upper_bound(times, budget_seconds)
        reachable = [rows[i][1] for i in range(cutoff + 1)]

        options: list[TripOption] = []

        # Option 1: stay put at the origin and wait for the next jeep.
        wait, vehicle = self._best_wait(origin, line)
        ride = self.ride_seconds(line, origin, target)
        if wait < float("inf") and ride < float("inf"):
            options.append(
                TripOption("Wait at", origin, 0.0, wait, ride, wait + ride, vehicle)
            )

        # Option 2: walk to another stop on the line, wait, then ride.
        for stop in reachable:
            if stop.label == origin:
                continue  # that is exactly the "Wait at" option
            if stop.label == target:
                continue  # walking to the target needs no jeep; handled below
            walk_time = walk_distances[self.walk_graph.index_of(stop.walk_vertex)]
            stop_wait, stop_vehicle = self._best_wait(stop.label, line)
            stop_ride = self.ride_seconds(line, stop.label, target)
            if stop_wait == float("inf") or stop_ride == float("inf"):
                continue
            options.append(
                TripOption(
                    "Walk to", stop.label, walk_time, stop_wait, stop_ride,
                    walk_time + stop_wait + stop_ride, stop_vehicle,
                )
            )

        # Option 3: skip the jeep and walk straight to the target.
        direct_walk = walk_distances[self.walk_graph.index_of(
            self.stop_by_label.get(target).walk_vertex
        )]
        if direct_walk <= budget_seconds:
            options.append(
                TripOption("Walk directly to", target, direct_walk, 0.0, 0.0,
                           direct_walk, "")
            )

        ranked = merge_sort(
            options, key=lambda option: (option.total, option.wait_seconds, option.stop_label)
        )
        if ranked:
            ranked[0].is_recommended = True
        return ranked

    def explain_heap(self, keys: list[float]) -> list[float]:
        """Extract all keys from a fresh heap: sorts ascending, O(n log n)."""
        from .structures import BinaryMinHeap

        heap = BinaryMinHeap((key, None) for key in keys)
        return [heap.extract_min()[0] for _ in range(len(heap))]
