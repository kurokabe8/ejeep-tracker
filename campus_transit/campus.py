"""Ateneo Loyola Heights campus network used by the prototype.

Two e-jeep lines run on the campus.  The station order and the approximate
riding times between consecutive stations were supplied by the project team:

    Line A: Xavier -> Cervini (20s) -> LST (80s) -> Gate 1 (180s) ->
            JSEC (160s) -> Leong Hall (200s) -> Xavier (120s)
    Line B: Xavier -> Cervini (20s) -> Ateneo High School (120s) ->
            Moro Lorenzo (30s) -> Bellarmine (200s) -> Arete (150s) ->
            Xavier (130s)

Xavier and Cervini are served by both lines.  A jeep dwells about 10 seconds
at every station, so the cost of an edge (u, v) is riding_time(u, v) + dwell(v),
which is exactly what a rider experiences before the doors open at v.

Walking times are *derived*, not typed: walking is about 4.5 times slower than
riding the same segment (1.2 m/s on foot against roughly 20 km/h for the jeep),
so walk_time(u, v) = riding_time(u, v) * WALK_MULTIPLIER.  If measured walking
times become available they can replace the derivation below without touching
the algorithms.
"""

from __future__ import annotations

from .model import Stop, TransitSystem, Vehicle
from .structures import SparseGraph

LINE_A = ["Xavier", "Cervini", "LST", "Gate 1", "JSEC", "Leong Hall"]
# Riding seconds for each consecutive pair, closing the loop back to Xavier.
LINE_A_MOVING = [20, 80, 180, 160, 200, 120]

LINE_B = ["Xavier", "Cervini", "Ateneo High School", "Moro Lorenzo", "Bellarmine", "Arete"]
LINE_B_MOVING = [20, 120, 30, 200, 150, 130]

# Every station costs about 10 seconds of boarding/alighting time.
DWELL_SECONDS = 10

# Walking is roughly 4.5x slower than riding: 1.2 m/s on foot versus ~20 km/h.
WALK_MULTIPLIER = 4.5


def _derive_walkways(labels: list[str], moving: list[int]) -> list[tuple[str, str, int]]:
    """Turn each riding segment into an undirected walking time."""
    walkways = []
    count = len(labels)
    for index, seconds in enumerate(moving):
        a = labels[index]
        b = labels[(index + 1) % count]
        walkways.append((a, b, round(seconds * WALK_MULTIPLIER)))
    return walkways


def _unique(edges: list[tuple[str, str, int]]) -> list[tuple[str, str, int]]:
    """Drop duplicates (Xavier-Cervini belongs to both lines)."""
    seen = set()
    unique_edges = []
    for a, b, seconds in edges:
        key = frozenset((a, b))
        if key in seen:
            continue
        seen.add(key)
        unique_edges.append((a, b, seconds))
    return unique_edges


WALKWAYS = _unique(_derive_walkways(LINE_A, LINE_A_MOVING) + _derive_walkways(LINE_B, LINE_B_MOVING))


def _lines_for(label: str) -> tuple[str, ...]:
    lines = []
    if label in LINE_A:
        lines.append("Line A")
    if label in LINE_B:
        lines.append("Line B")
    return tuple(lines)


# One Stop record per unique label, remembering every line that serves it.
_STOP_LABELS = list(dict.fromkeys(LINE_A + LINE_B))
STOPS = [Stop(label, _lines_for(label), label) for label in _STOP_LABELS]

VEHICLES = [
    Vehicle("E-Jeep A1", "Line A", "JSEC"),
    Vehicle("E-Jeep A2", "Line A", "Xavier"),
    Vehicle("E-Jeep B1", "Line B", "Arete"),
    Vehicle("E-Jeep B2", "Line B", "Moro Lorenzo"),
]

# The illustrative times from the proposal's worked example.  These are kept
# as explicit data (not derived from the campus graph) so the report and demo
# reproduce the paper's numbers exactly.
WORKED_EXAMPLE = {
    "rider_location": "library entrance",
    "walk_seconds": {"A": 95, "B": 160, "C": 240, "D": 310},
    "best_eta_seconds": {"A": 180, "B": 40, "C": 120, "D": 60},
    "budget_seconds": 300,
}


def _build_line_graph(labels: list[str], moving: list[int]) -> SparseGraph:
    """Build a directed cycle where w(u, v) = riding(u, v) + dwell(v)."""
    graph = SparseGraph(directed=True)
    for label in labels:
        graph.add_vertex(label)
    for index, label in enumerate(labels):
        target = labels[(index + 1) % len(labels)]
        graph.add_edge(
            graph.index_of(label),
            graph.index_of(target),
            moving[index] + DWELL_SECONDS,
        )
    return graph


def build_system() -> TransitSystem:
    """Construct and seed the full prototype system."""
    line_graphs = {
        "Line A": _build_line_graph(LINE_A, LINE_A_MOVING),
        "Line B": _build_line_graph(LINE_B, LINE_B_MOVING),
    }

    walk = SparseGraph(directed=False)
    for a, b, seconds in WALKWAYS:
        walk.add_edge(walk.add_vertex(a), walk.add_vertex(b), seconds)
    for stop in STOPS:
        walk.add_vertex(stop.walk_vertex)

    return TransitSystem(line_graphs, walk, STOPS, VEHICLES)
