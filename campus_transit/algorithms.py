from __future__ import annotations

from collections import deque
from typing import Any, Callable, TypeVar

from .structures import BinaryMinHeap, SparseGraph

T = TypeVar("T")
K = TypeVar("K")


def bfs_reachable(graph: SparseGraph, source: int) -> list[int]:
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
            continue
        settled[vertex] = True
        for neighbour, weight in graph.neighbors(vertex):
            if settled[neighbour]:
                continue
            candidate = tentative + weight
            if candidate < distances[neighbour]:
                distances[neighbour] = candidate
                predecessors[neighbour] = vertex
                heap.insert(candidate, neighbour)

    return distances, predecessors


def merge_sort(
    records: list[T], key: Callable[[T], K] | None = None, reverse: bool = False
) -> list[T]:

    if len(records) <= 1:
        return list(records)

    def sort_key(record: T) -> K:
        return key(record) if key is not None else record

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
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1


def exponential_moving_average(
    previous: float, observed: float, alpha: float = 0.3
) -> float:

    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must be in [0, 1]")
    return (1.0 - alpha) * previous + alpha * observed
