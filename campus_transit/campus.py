"""Ateneo Loyola Heights campus network used by the prototype.

Two e-jeep lines run on the campus:

    Line A: Gate 1 -> JSEC -> Leong Hall -> RBR -> Xavier -> Cervini -> LST
    Line B: Arete -> Xavier -> Cervini -> Ateneo High School ->
            Moro Lorenzo -> Bellarmine

Xavier and Cervini are served by both lines.  Each line is a directed cycle in
the order the jeeps travel.  Segment times are illustrative so the algorithms
can be demonstrated end to end without a live GPS feed.
"""

from __future__ import annotations

from .model import Stop, TransitSystem, Vehicle
from .structures import SparseGraph

LINE_A = ["Gate 1", "JSEC", "Leong Hall", "RBR", "Xavier", "Cervini", "LST"]
LINE_B = [
    "Arete",
    "Xavier",
    "Cervini",
    "Ateneo High School",
    "Moro Lorenzo",
    "Bellarmine",
]

# Expected moving seconds for each consecutive pair of stops on a line.
LINE_A_MOVING = [60, 70, 50, 80, 55, 65, 75]
LINE_B_MOVING = [70, 55, 60, 75, 65, 80]

# Expected dwell seconds at each stop (boarding / alighting).
DWELL = {
    "Gate 1": 15,
    "JSEC": 20,
    "Leong Hall": 15,
    "RBR": 10,
    "Xavier": 25,
    "Cervini": 20,
    "LST": 15,
    "Arete": 20,
    "Ateneo High School": 15,
    "Moro Lorenzo": 15,
    "Bellarmine": 10,
}

# Undirected pedestrian walkways: (a, b, walking seconds).  Weights are
# segment length / 1.2 m/s plus a penalty for stairs or road crossings.
# Consecutive stops on each line are linked; Xavier and Cervini join the lines.
WALKWAYS = [
    ("Gate 1", "JSEC", 240),
    ("JSEC", "Leong Hall", 210),
    ("Leong Hall", "RBR", 190),
    ("RBR", "Xavier", 260),
    ("Xavier", "Cervini", 230),
    ("Cervini", "LST", 200),
    ("LST", "Gate 1", 250),
    ("Arete", "Xavier", 280),
    ("Cervini", "Ateneo High School", 240),
    ("Ateneo High School", "Moro Lorenzo", 210),
    ("Moro Lorenzo", "Bellarmine", 190),
    ("Bellarmine", "Arete", 260),
]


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
    """Build a directed cycle where w(u, v) = moving(u, v) + dwell(v)."""
    graph = SparseGraph(directed=True)
    for label in labels:
        graph.add_vertex(label)
    for index, label in enumerate(labels):
        target = labels[(index + 1) % len(labels)]
        graph.add_edge(
            graph.index_of(label),
            graph.index_of(target),
            moving[index] + DWELL[target],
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
