"""Campus Transit at a Glance -- MSYS 30 final project.

A graph-based e-jeep tracking and optimal stop recommendation prototype.
All course data structures and algorithms are implemented from scratch.
"""

from .algorithms import (
    binary_search,
    binary_search_recursive,
    bfs_reachable,
    dijkstra,
    exponential_moving_average,
    linear_search,
    merge_sort,
    upper_bound,
)
from .campus import build_system
from .model import Stop, TransitSystem, TripOption, Vehicle
from .structures import BinaryMinHeap, ChainedHashTable, SparseGraph

__all__ = [
    "BinaryMinHeap",
    "ChainedHashTable",
    "SparseGraph",
    "dijkstra",
    "bfs_reachable",
    "merge_sort",
    "binary_search",
    "binary_search_recursive",
    "upper_bound",
    "linear_search",
    "exponential_moving_average",
    "TransitSystem",
    "Vehicle",
    "Stop",
    "build_system",
]
