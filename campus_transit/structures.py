"""Course data structures used by Campus Transit at a Glance.

Everything here is implemented from scratch (no ``heapq`` / ``dict`` shortcuts in
the algorithmic paths) so the cost of every operation is auditable.  Each class
carries the invariant that makes its Big-O claim true.
"""

from __future__ import annotations

from typing import Any, Iterable, Iterator


class BinaryMinHeap:
    """Array-backed binary min-heap, **1-indexed** to match the lecture.

    The course slides store the root at ``A[1]`` and give::

        Parent(i) = floor(i / 2)
        Left(i)   = 2i
        Right(i)  = 2i + 1

    Slot 0 is therefore an unused sentinel, kept so those formulas hold
    verbatim in the code.  (Python lists are 0-indexed, so the 0-indexed
    variant would shift every formula by one; this form is the lecture's.)

    Invariants
    ----------
    * The tree is complete, so its height is floor(log2(n)).
    * Every parent key is <= the keys of its children.

    Because the tree is complete and only the last slot is ever removed on
    extract-min, sift-up/sift-down touch at most one root-to-leaf path:
    O(log n) per insert and extract-min, O(1) for peek, O(n) space.
    ``comparisons`` is an instrument counter used by the complexity benchmark.
    """

    def __init__(self, items: Iterable[tuple[float, Any]] | None = None) -> None:
        # A[0] is the sentinel; real entries live at A[1..n].
        self._data: list[Any] = [None]
        self._sequence = 0
        self.comparisons = 0
        if items is not None:
            self.heapify(items)

    def __len__(self) -> int:
        return len(self._data) - 1

    def is_empty(self) -> bool:
        return len(self._data) == 1

    def peek(self) -> tuple[float, Any]:
        if self.is_empty():
            raise IndexError("peek from an empty min-heap")
        key, _, value = self._data[1]
        return key, value

    def insert(self, key: float, value: Any = None) -> None:
        """Insert at the next free slot, then sift up.  O(log n)."""
        self._data.append((key, self._sequence, value))
        self._sequence += 1
        self._sift_up(len(self._data) - 1)

    def extract_min(self) -> tuple[float, Any]:
        """Return the root, move the last leaf into A[1], sift down.  O(log n)."""
        if self.is_empty():
            raise IndexError("extract-min from an empty min-heap")
        key, _, value = self._data[1]
        last = self._data.pop()
        if len(self._data) > 1:
            self._data[1] = last
            self._sift_down(1)
        return key, value

    def heapify(self, items: Iterable[tuple[float, Any]]) -> None:
        """Bottom-up heap construction in O(n), not O(n log n)."""
        self._data = [None]
        for key, value in items:
            self._data.append((key, self._sequence, value))
            self._sequence += 1
        for index in range(len(self._data) // 2, 0, -1):
            self._sift_down(index)

    def _below(self, a: int, b: int) -> bool:
        """True when entry ``a`` sorts before ``b`` by (key, sequence)."""
        self.comparisons += 1
        return (self._data[a][0], self._data[a][1]) < (
            self._data[b][0], self._data[b][1]
        )

    def _sift_up(self, index: int) -> None:
        while index > 1:
            parent = index // 2          # lecture: Parent(i) = floor(i / 2)
            if not self._below(index, parent):
                break
            self._data[parent], self._data[index] = self._data[index], self._data[parent]
            index = parent

    def _sift_down(self, index: int) -> None:
        last_index = len(self._data) - 1
        while True:
            left = 2 * index             # lecture: Left(i) = 2i
            right = 2 * index + 1        # lecture: Right(i) = 2i + 1
            smallest = index
            if left <= last_index and self._below(left, smallest):
                smallest = left
            if right <= last_index and self._below(right, smallest):
                smallest = right
            if smallest == index:
                break
            self._data[index], self._data[smallest] = self._data[smallest], self._data[index]
            index = smallest


class ChainedHashTable:
    """Hash table with separate chaining.

    A key is hashed into one of ``capacity`` buckets; collisions are kept in a
    small list at that bucket.  The table doubles when the load factor passes
    0.75, so the average chain stays bounded and put/get/delete are O(1)
    average-case (O(n) only in the degenerate all-collide case).
    """

    DEFAULT_CAPACITY = 16
    MAX_LOAD_FACTOR = 0.75

    def __init__(self, capacity: int = DEFAULT_CAPACITY) -> None:
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._buckets: list[list[tuple[Any, Any]]] = [[] for _ in range(capacity)]
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def __contains__(self, key: Any) -> bool:
        return self.get(key, _MISSING) is not _MISSING

    @staticmethod
    def _hash(key: Any, capacity: int) -> int:
        """Polynomial rolling hash, deterministic across runs.

        Keys are short (a stop id or a (vehicle, stop) pair), so the key length
        is a bounded constant and hashing is O(1) for our data.
        """
        value = 0
        for char in repr(key):
            value = (value * 31 + ord(char)) & 0xFFFFFFFF
        return value % capacity

    def put(self, key: Any, value: Any) -> None:
        bucket_index = self._hash(key, len(self._buckets))
        bucket = self._buckets[bucket_index]
        for position, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[position] = (key, value)
                return
        bucket.append((key, value))
        self._size += 1
        if self._size / len(self._buckets) > self.MAX_LOAD_FACTOR:
            self._resize()

    def get(self, key: Any, default: Any = None) -> Any:
        bucket = self._buckets[self._hash(key, len(self._buckets))]
        for stored_key, stored_value in bucket:
            if stored_key == key:
                return stored_value
        return default

    def delete(self, key: Any) -> bool:
        bucket = self._buckets[self._hash(key, len(self._buckets))]
        for position, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                del bucket[position]
                self._size -= 1
                return True
        return False

    def keys(self) -> list[Any]:
        return [key for bucket in self._buckets for key, _ in bucket]

    def items(self) -> Iterator[tuple[Any, Any]]:
        for bucket in self._buckets:
            yield from bucket

    def _resize(self) -> None:
        old_items = list(self.items())
        self._buckets = [[] for _ in range(len(self._buckets) * 2)]
        self._size = 0
        for key, value in old_items:
            self.put(key, value)


_MISSING = object()


class SparseGraph:
    """Array-backed adjacency list: one vertex record with a neighbour map.

    Space is O(V + E) instead of the O(V^2) an adjacency matrix would need,
    which matters for the sparse (~30 vertices, ~40 edges) campus network.
    """

    def __init__(self, directed: bool = True) -> None:
        self.directed = directed
        self.labels: list[str] = []
        self._index: ChainedHashTable = ChainedHashTable()
        self._adjacency: list[ChainedHashTable] = []
        self.edge_count = 0

    @property
    def vertex_count(self) -> int:
        return len(self.labels)

    def add_vertex(self, label: str) -> int:
        existing = self._index.get(label)
        if existing is not None:
            return existing
        index = len(self.labels)
        self.labels.append(label)
        self._index.put(label, index)
        self._adjacency.append(ChainedHashTable())
        return index

    def index_of(self, label: str) -> int:
        index = self._index.get(label)
        if index is None:
            raise KeyError(f"unknown vertex: {label!r}")
        return index

    def add_edge(self, source: int, target: int, weight: float) -> None:
        neighbours = self._adjacency[source]
        if weight < neighbours.get(target, float("inf")):
            if neighbours.get(target) is None:
                self.edge_count += 1
            neighbours.put(target, weight)
        if not self.directed:
            reverse = self._adjacency[target]
            if weight < reverse.get(source, float("inf")):
                if reverse.get(source) is None:
                    self.edge_count += 1
                reverse.put(source, weight)

    def neighbors(self, vertex: int) -> list[tuple[int, float]]:
        """Return ``(neighbour_index, weight)`` pairs for a vertex."""
        return list(self._adjacency[vertex].items())

    def weight(self, source: int, target: int) -> float | None:
        return self._adjacency[source].get(target)
