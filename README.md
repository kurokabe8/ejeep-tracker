# Campus Transit at a Glance 🚐

**A graph-based real-time e-jeep tracking and optimal stop recommendation system.**

Final project for **MSYS 30 — Data Structures and Algorithms**
Ateneo de Manila University · Cedric Ross M. Alipis & Marco Luis P. Bartolo

---

## The problem

The Ateneo de Manila campus e-jeepneys publish neither vehicle positions nor a
timetable. A rider standing between two or three stops has no way to know which
one to walk to. The right answer couples two quantities that change while you
walk:

- **walking time** to the stop, and
- **expected wait** once you arrive.

The nearest stop is frequently *not* the best one — if a vehicle has just passed
it, a slightly farther stop with a vehicle 40 seconds away wins.

## The solution

Two components share one graph model:

1. **Arrival estimation** — the road network is a weighted directed graph.
   One **Dijkstra** sweep per vehicle per refresh yields the ETA to *every*
   downstream stop at once, stored in a hash-mapped arrival table. Cost is
   `K · O((V+E) log V)` for `K` vehicles, shared by all riders.
2. **Walking & candidates** — a second graph models walkways. One Dijkstra run
   from the rider's position gives walking times to all stops; a **binary
   search** prunes those outside the walking budget.
3. **Ranking** — each surviving stop is scored as

   ```
   score(s) = walk(rider, s) + min_k ETA(vehicle_k, s)
   ```

   and ranked with a **stable merge sort**, returning the top three with the
   walk/wait breakdown so the rider can see *why*.

![GUI screenshot](docs/gui_screenshot.png)

## Lines served

| Line | Stops (in travel order) |
|---|---|
| **Line A** | Xavier → Cervini (20s) → LST (80s) → Gate 1 (180s) → JSEC (160s) → Leong Hall (200s) → Xavier (120s) |
| **Line B** | Xavier → Cervini (20s) → Ateneo High School (120s) → Moro Lorenzo (30s) → Bellarmine (200s) → Arete (150s) → Xavier (130s) |

**Xavier** and **Cervini** are shared by both lines. Each line is its own
directed cycle, so a vehicle's Dijkstra sweep only reaches stops on its own
line — a jeep on Line A never claims to serve a Line B-only stop.

### Where the numbers come from

- **Riding times** between consecutive stations: supplied by the project team
  (the values in parentheses above).
- **Dwell**: every station costs about **10 s** to board and alight, so an edge
  costs `riding(u, v) + 10`.
- **Walking times** are **derived, not typed**: walking is about 4.5× slower
  than riding (1.2 m/s on foot versus roughly 20 km/h), so
  `walk(u, v) = riding(u, v) × 4.5`. Replace the derivation with measured
  walking times and no algorithm changes.

## Quick start

Requires **Python 3.10+**. No third-party packages — standard library only.

```bash
git clone https://github.com/kurokabe8/ejeep-tracker.git
cd ejeep-tracker

python gui.py                 # desktop UI (Tkinter)
python -m campus_transit      # command-line demo
python -m unittest discover -s tests -v    # test suite
```

**Windows:** just double-click **`Open UI.bat`**.

In the UI: pick a **line**, a **your stop** and a **target stop**, set the
maximum you're willing to walk, then click **Find best option**. The app shows
a recommendation banner (**STAY** or **WALK to …**) and a table of every option
ranked by `walk + wait + ride`. **Advance jeeps** moves the fleet one stop and
re-scores, showing how the advice changes as the tracker updates.

## Project layout

```
campus_transit/
  structures.py   BinaryMinHeap, ChainedHashTable, SparseGraph (from scratch)
  algorithms.py   Dijkstra, BFS, merge sort, binary search (+recursive), EMA
  model.py        TransitSystem: arrivals, walking, scoring, ranking
  campus.py       campus graph data + worked example
  cli.py          deterministic command-line demo
gui.py            Tkinter interface
tests/            unittest suite (16 tests, 31,845 differential checks)
```

## Data structures and algorithms

Every structure is implemented by hand — no `heapq` or `dict` shortcuts in the
algorithmic paths — so each cost is auditable in the code.

| Structure / algorithm | Role | Cost |
|---|---|---|
| Binary min-heap | Dijkstra frontier (lazy deletion) | `O(log V)` per op |
| Hash map (separate chaining) | stop index, neighbour weights, ETA table | `O(1)` average |
| Array-backed adjacency list | sparse storage for both graphs | `O(V+E)` space |
| FIFO queue + BFS | snap a noisy fix to a reachable vertex | `O(V+E)` |
| Dijkstra | arrivals per vehicle; walking per rider | `O((V+E) log V)` |
| Merge sort (recursive, stable) | rank candidate stops | `O(n log n)` worst |
| Binary search | walking-budget filter, identifier lookup | `O(log n)` |
| Linear search | baseline / edge scan when snapping | `O(n)` |

### Design choices worth defending

- **Dijkstra, not Prim/Kruskal.** An MST minimises total edge weight across the
  graph; it does not give the shortest path from one specific vehicle to each
  stop. The query is point-to-all shortest path, so Dijkstra is the direct tool.
- **Merge sort, not quicksort.** `O(n log n)` in the worst case (no bad pivot),
  and stability makes deterministic tie-breaking reproducible.
- **Lazy-deletion heap.** The course heap has no efficient decrease-key, so an
  improved distance is pushed as a new entry and stale entries are skipped when
  their vertex is already settled. Non-negative weights make this correct.

## Complexity

| Operation | Time | Space |
|---|---|---|
| Preprocessing (build graphs, index stops) | `O(V+E)` | `O(V+E)` |
| Arrival refresh (K vehicles) | `O(K(V+E) log V)` | `O(Kn)` |
| Rider query | `O((V+E) log V + n log n)` | `O(V+E)` |

The naive alternative — a shortest-path query per (rider, stop) pair — costs
`O(n(V+E) log V)` per query and grows with the crowd. This design pays the graph
cost once per vehicle and amortises it across every rider.

## Worked example

Rider at the library entrance, 300 s walking budget:

| Stop | Walk | Wait | Score | Status |
|---|---:|---:|---:|---|
| A | 95 | 180 | 275 | candidate |
| B | 160 | 40 | **200** | candidate |
| C | 240 | 120 | 360 | candidate |
| D | 310 | 60 | 370 | pruned (over budget) |

Ranking returns **B, A, C** — the nearest stop (A) loses to B because a vehicle
reaches B in 40 seconds.

## Testing

Boundary and randomized differential testing against trusted references
(`heapq`, `dict`, `bisect`, `sorted`, Bellman–Ford):

```
Ran 16 tests — OK
31,845 differential/assertion checks
```

## License

Coursework submitted for MSYS 30, Ateneo de Manila University.
