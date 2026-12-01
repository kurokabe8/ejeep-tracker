"""Ateneo Loyola Heights campus network used by the prototype.

The graph is illustrative: it models the e-jeep loop and the pedestrian
walkways with plausible segment times so the algorithms can be demonstrated
end to end without a live GPS feed.
"""

from __future__ import annotations

from .model import Stop, TransitSystem, Vehicle
from .structures import SparseGraph

# Directed e-jeep loop: (source, target, expected moving seconds).
ROAD_SEGMENTS = [
    ("Gate", "Library", 70),
    ("Library", "Quad", 60),
    ("Quad", "Canteen", 80),
    ("Canteen", "Gym", 90),
    ("Gym", "Dorm", 100),
    ("Dorm", "Admin", 110),
    ("Admin", "Science", 90),
    ("Science", "Gate", 120),
    ("Library", "Admin", 150),  # shortcut that skips four stops
]

# Undirected pedestrian walkways: (a, b, walking seconds).  Weights are
# segment length / 1.2 m/s plus a penalty for stairs or road crossings.
WALKWAYS = [
    ("LibraryEntrance", "QuadWalk", 95),
    ("LibraryEntrance", "AdminWalk", 160),
    ("QuadWalk", "CanteenWalk", 70),
    ("AdminWalk", "ScienceWalk", 80),
    ("CanteenWalk", "GymWalk", 60),
    ("ScienceWalk", "GateWalk", 130),
    ("GateWalk", "LibraryEntrance", 100),
    ("QuadWalk", "AdminWalk", 90),
    ("GymWalk", "DormWalk", 70),
    ("DormWalk", "ScienceWalk", 90),
]

STOPS = [
    Stop("Gate", "North", "Gate", "GateWalk"),
    Stop("Library", "North", "Library", "LibraryEntrance"),
    Stop("Quad", "Central", "Quad", "QuadWalk"),
    Stop("Canteen", "Central", "Canteen", "CanteenWalk"),
    Stop("Admin", "Central", "Admin", "AdminWalk"),
    Stop("Gym", "South", "Gym", "GymWalk"),
    Stop("Dorm", "South", "Dorm", "DormWalk"),
    Stop("Science", "South", "Science", "ScienceWalk"),
]

VEHICLES = [
    Vehicle("E-Jeep 1", "Library"),
    Vehicle("E-Jeep 2", "Canteen"),
    Vehicle("E-Jeep 3", "Science"),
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


def build_system() -> TransitSystem:
    """Construct and seed the full prototype system."""
    road = SparseGraph(directed=True)
    walk = SparseGraph(directed=False)
    for source, target, seconds in ROAD_SEGMENTS:
        road.add_edge(road.add_vertex(source), road.add_vertex(target), seconds)
    for a, b, seconds in WALKWAYS:
        walk.add_edge(walk.add_vertex(a), walk.add_vertex(b), seconds)
    # Ensure every walk vertex referenced by a stop exists.
    for stop in STOPS:
        walk.add_vertex(stop.walk_vertex)
    return TransitSystem(road, walk, STOPS, VEHICLES)
