"""Algorithms used by Campus Transit at a Glance.

All routines are written against the course data structures in ``structures.py``
so their complexity follows directly from the operations they call.
"""

from __future__ import annotations

from collections import deque
from typing import Any, Callable, TypeVar

from .structures import BinaryMinHeap, SparseGraph

T = TypeVar("T")
K = TypeVar("K")


# --------------------------------------------------------------------------
# Graph algorithms
# --------------------------------------------------------------------------

def bfs_reachable(graph: SparseGraph, source: int) -> list[int]:
    """Breadth-first search from ``source``; returns vertices in visit order.

    A FIFO queue holds the frontier.  Each vertex is enqueued at most once, so
    every edge is examined once: O(V + E) time, O(V) space.
    """
    visited = [False] * graph.vertex_count
    order: list[int] = []
    queue: deque[int] = deque([source])
    visited[source] = True
    while queue:
        vertex = queue.popleft()
        order.append(vertex)
        for neighbour, _ in graph.neighbors(vertex):
            if not visited[neighbour]:
                visited[neighbour] = True
                queue.append(neighbour)
    return order


def dijkstra(graph: SparseGraph, source: int) -> tuple[list[float], list[int | None]]:
    """Single-source shortest paths with a lazy-deletion binary min-heap.

    Returns ``(distances, predecessors)``.  Unreachable vertices keep
    ``float('inf')`` and predecessor ``None``.

    The heap has no decrease-key operation, so relaxing an edge pushes a new
    entry instead of updating an old one.  A stale entry is skipped when its
    vertex is already settled; because edge weights are non-negative, a stale
    entry can never hold a distance smaller than the settled one, so skipping
    it is safe.  Each vertex is settled once and each edge relaxed once, with
    O(log V) heap work per relaxation: O((V + E) log V) time, O(V) space.
    """
    count = graph.vertex_count
    distances = [float("inf")] * count
    predecessors: list[int | None] = [None] * count
    settled = [False] * count
    heap = BinaryMinHeap()

    distances[source] = 0.0
    heap.insert(0.0, source)

    while not heap.is_empty():
        tentative, vertex = heap.extract_min()
        if settled[vertex]:
            continue  # stale entry from lazy deletion
        settled[vertex] = True
        for neighbour, weight in graph.neighbors(vertex):
            if settled[neighbour]:
                continue
            candidate = tentative + weight
            if candidate < distances[neighbour]:
                distances[neighbour] = candidate
                predecessors[neighbour] = vertex
                heap.insert(candidate, neighbour)  # lazy decrease-key

    return distances, predecessors


def reconstruct_path(
    predecessors: list[int | None], source: int, target: int
) -> list[int]:
    """Walk predecessors back from ``target`` to ``source``.  O(V) worst case."""
    path: list[int] = []
    current: int | None = target
    while current is not None:
        path.append(current)
        if current == source:
            break
        current = predecessors[current]
    if path[-1] != source:
        return []
    path.reverse()
    return path


# --------------------------------------------------------------------------
# Sorting and searching
# --------------------------------------------------------------------------

def merge_sort(
    records: list[T], key: Callable[[T], K] | None = None, reverse: bool = False
) -> list[T]:
    """Stable recursive merge sort.  O(n log n) time, O(n) auxiliary space.

    Stability comes from taking the LEFT element when the two keys compare
    equal, so records with equal scores keep their incoming tie-break order.
    Unlike quicksort there is no bad pivot: the worst case is still O(n log n).
    """
    if len(records) <= 1:
        return list(records)

    def sort_key(record: T) -> K:
        return key(record) if key is not None else record  # type: ignore[return-value]

    middle = len(records) // 2
    left = merge_sort(records[:middle], key, reverse)
    right = merge_sort(records[middle:], key, reverse)
    return _merge(left, right, sort_key, reverse)


def _merge(
    left: list[T], right: list[T], key: Callable[[T], K], reverse: bool
) -> list[T]:
    merged: list[T] = []
    i = j = 0
    while i < len(left) and j < len(right):
        left_key, right_key = key(left[i]), key(right[j])
        # Strict comparison: take from the RIGHT only when its key is strictly
        # smaller.  On ties the LEFT record is taken first, which is what makes
        # the sort stable (Python's sorted() behaves the same way).
        take_left = left_key <= right_key if not reverse else left_key >= right_key
        if take_left:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


def binary_search(sorted_values: list[K], target: K) -> int:
    """Iterative binary search; index of ``target`` or ``-1``.  O(log n)."""
    low, high = 0, len(sorted_values) - 1
    while low <= high:
        mid = (low + high) // 2
        value = sorted_values[mid]
        if value == target:
            return mid
        if value < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1


def binary_search_recursive(
    sorted_values: list[K], target: K, low: int = 0, high: int | None = None
) -> int:
    """Recursive binary search (the course's recursive variant).  O(log n)."""
    if high is None:
        high = len(sorted_values) - 1
    if low > high:
        return -1
    mid = (low + high) // 2
    value = sorted_values[mid]
    if value == target:
        return mid
    if value < target:
        return binary_search_recursive(sorted_values, target, mid + 1, high)
    return binary_search_recursive(sorted_values, target, low, mid - 1)


def upper_bound(sorted_values: list[K], limit: K) -> int:
    """Index of the last value <= ``limit``, or ``-1``.  O(log n).

    This is what the walking-budget filter uses: the sorted stop array is
    cut at the largest walking time the rider can afford.
    """
    low, high = 0, len(sorted_values) - 1
    answer = -1
    while low <= high:
        mid = (low + high) // 2
        if sorted_values[mid] <= limit:
            answer = mid
            low = mid + 1
        else:
            high = mid - 1
    return answer


def linear_search(values: list[K], target: K) -> int:
    """Baseline sequential search; index of ``target`` or ``-1``.  O(n)."""
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1


# --------------------------------------------------------------------------
# Estimation helper
# --------------------------------------------------------------------------

def exponential_moving_average(
    previous: float, observed: float, alpha: float = 0.3
) -> float:
    """x <- (1-alpha)x + alpha*observed.  O(1)."""
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must be in [0, 1]")
    return (1.0 - alpha) * previous + alpha * observed
