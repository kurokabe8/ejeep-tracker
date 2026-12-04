from __future__ import annotations

from dataclasses import dataclass

from .algorithms import (
    binary_search_recursive,
    dijkstra,
    exponential_moving_average,
    merge_sort,
    upper_bound,
)
from .structures import ChainedHashTable, SparseGraph

WALKING_SPEED_MPS = 1.2
DEFAULT_BUDGET_SECONDS = 6 * 60
DEFAULT_ALPHA = 0.3

@dataclass


class Vehicle:
    name: str
    line: str
    vertex_label: str

@dataclass


class Stop:
    label: str
    lines: tuple[str, ...]
    walk_vertex: str

@dataclass


class TripOption:
    action: str
    stop_label: str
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

        self.moving_time: ChainedHashTable = ChainedHashTable()
        self.dwell_time: ChainedHashTable = ChainedHashTable()
        self._seed_weights()

        self.eta_table: ChainedHashTable = ChainedHashTable()

        self._zone_cache: ChainedHashTable = ChainedHashTable()

        self._reverse_cache: ChainedHashTable = ChainedHashTable()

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

        graph = self.line_graphs[line]
        edge = (line, graph.index_of(source_label), graph.index_of(target_label))
        old_moving = self.moving_time.get(edge, 0.0)
        old_dwell = self.dwell_time.get(edge, 0.0)
        new_moving = exponential_moving_average(old_moving, moving, self.alpha)
        new_dwell = exponential_moving_average(old_dwell, dwell, self.alpha)
        self.moving_time.put(edge, new_moving)
        self.dwell_time.put(edge, new_dwell)
        graph.add_edge(edge[1], edge[2], new_moving + new_dwell)

        self._zone_cache = ChainedHashTable()

    def refresh_arrivals(self) -> None:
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

    def _zone_sorted(self, zone: str) -> list[tuple[float, str]]:
        cached = self._zone_cache.get(zone)
        if cached is not None:
            return cached

        zone_stops = [stop for stop in self.stops if zone in stop.lines]
        if not zone_stops:
            return []

        origin = self.walk_graph.index_of(zone_stops[0].walk_vertex)
        distances, _ = dijkstra(self.walk_graph, origin)
        rows = [
            (distances[self.walk_graph.index_of(stop.walk_vertex)], stop.label)
            for stop in zone_stops
        ]
        rows = merge_sort(rows, key=lambda row: row[0])
        self._zone_cache.put(zone, rows)
        return rows

    def budget_filter(self, zone: str, budget_seconds: float) -> list[str]:
        rows = self._zone_sorted(zone)
        walking_times = [row[0] for row in rows]
        last = upper_bound(walking_times, budget_seconds)
        return [rows[index][1] for index in range(last + 1)]

    def find_stop(self, stop_label: str) -> Stop | None:
        ordered = merge_sort(self.stops, key=lambda stop: stop.label)
        labels = [stop.label for stop in ordered]
        index = binary_search_recursive(labels, stop_label)
        return ordered[index] if index >= 0 else None

    def advance_vehicles(self) -> None:
        for vehicle in self.vehicles:
            labels = self.line_graphs[vehicle.line].labels
            current = labels.index(vehicle.vertex_label)
            vehicle.vertex_label = labels[(current + 1) % len(labels)]

    def _reverse_graph(self, line: str) -> SparseGraph:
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

        if origin not in self.line_graphs[line].labels:
            raise ValueError(f"{origin!r} is not on {line}")
        if target not in self.line_graphs[line].labels:
            raise ValueError(f"{target!r} is not on {line}")

        self.refresh_arrivals()

        walk_index = self.walk_graph.index_of(self.stop_by_label.get(origin).walk_vertex)
        walk_distances, _ = dijkstra(self.walk_graph, walk_index)

        line_stops = [stop for stop in self.stops if line in stop.lines]

        rows = merge_sort(
            [(walk_distances[self.walk_graph.index_of(s.walk_vertex)], s) for s in line_stops],
            key=lambda row: row[0],
        )
        times = [row[0] for row in rows]
        cutoff = upper_bound(times, budget_seconds)
        reachable = [rows[i][1] for i in range(cutoff + 1)]

        options: list[TripOption] = []

        wait, vehicle = self._best_wait(origin, line)
        ride = self.ride_seconds(line, origin, target)
        if wait < float("inf") and ride < float("inf"):
            options.append(
                TripOption("Wait at", origin, 0.0, wait, ride, wait + ride, vehicle)
            )

        for stop in reachable:
            if stop.label == origin:
                continue
            if stop.label == target:
                continue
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
