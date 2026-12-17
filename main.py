#!/usr/bin/env python3
"""Futoshiki Blitz solver.

Reads every /input/<id>.in batch file and writes /output/<id>.out.
Batch format: T, then per puzzle: 'N K', N grid lines (0 = empty),
K lines 'r1 c1 r2 c2' meaning grid[r1][c1] < grid[r2][c2]
(0-based coordinates). Rows/columns hold 1..N once; unique solution.
Output: N space-separated lines per puzzle, puzzles back to back.

Speed design (metric = fastest solver, stdlib only):
- Every cell carries a candidate domain as a bitmask (bit v-1 = value v).
- Constraint propagation to a fixed point before any guessing:
  * a fixed (singleton) cell removes its value from all row/column peers;
  * inequality arc consistency on bounds: for a < b, a loses every
    value >= max(domain b) and b loses every value <= min(domain a),
    which also subsumes static chain bounds (a cell under a chain of
    L forced-smaller cells can never hold a value <= L);
  * hidden singles: a value that fits in exactly one cell of a row
    or column is fixed there (and a value with no home fails fast).
- Branching only when propagation stalls: MRV (fewest candidates,
  ties broken by scan order), domains copied per node (<= 64 ints).
Measured locally: 32 sparse N=8 puzzles (0 givens, 112 inequalities)
solve in ~0.1 s total; typical batches are a few milliseconds.
"""

import os
import sys

INPUT_DIR = "/input"
OUTPUT_DIR = "/output"

# Popcount for every possible domain mask (N <= 8 -> mask < 256).
POPCOUNT = [bin(i).count("1") for i in range(256)]

# Per-N structure cache: peers[i], units (rows + columns).
_STRUCTURE = {}


def _structure(n):
    cached = _STRUCTURE.get(n)
    if cached is not None:
        return cached
    peers = []
    for i in range(n * n):
        r, c = divmod(i, n)
        peers.append([r * n + j for j in range(n) if j != c] +
                     [j * n + c for j in range(n) if j != r])
    units = ([[r * n + c for c in range(n)] for r in range(n)] +
             [[r * n + c for r in range(n)] for c in range(n)])
    _STRUCTURE[n] = (peers, units)
    return peers, units


def solve_one(n, grid, less_pairs):
    """Solve one puzzle in place; grid is a flat list of n*n ints.

    less_pairs: list of (a, b) flat indices with grid[a] < grid[b].
    Returns True when solved (the solution is guaranteed unique).
    """
    nn = n * n
    full = (1 << n) - 1
    peers, units = _structure(n)

    greater = [[] for _ in range(nn)]  # greater[i]: cells that must exceed i
    smaller = [[] for _ in range(nn)]  # smaller[i]: cells that must stay below i
    for a, b in less_pairs:
        greater[a].append(b)
        smaller[b].append(a)

    below = [0] + [(1 << (v - 1)) - 1 for v in range(1, n + 2)]  # values < v
    above = [full ^ ((1 << v) - 1) for v in range(n + 2)]        # values > v

    dom = [full] * nn
    for i, v in enumerate(grid):
        if v:
            dom[i] = 1 << (v - 1)

    sys.setrecursionlimit(10000)

    def propagate(dom, stack):
        """Singleton-peer removal + inequality bounds, to a fixed point."""
        in_stack = bytearray(nn)
        for i in stack:
            in_stack[i] = 1
        while stack:
            i = stack.pop()
            in_stack[i] = 0
            d = dom[i]
            if not d:
                return False
            if d & (d - 1) == 0:  # fixed cell: clear value from peers
                for p in peers[i]:
                    if dom[p] & d:
                        dom[p] &= ~d
                        if not dom[p]:
                            return False
                        if not in_stack[p]:
                            stack.append(p)
                            in_stack[p] = 1
            lo_i = (d & -d).bit_length()  # smallest candidate value
            hi_i = d.bit_length()         # largest candidate value
            for j in greater[i]:          # j must exceed some value of i
                nd = dom[j] & above[lo_i]
                if nd != dom[j]:
                    if not nd:
                        return False
                    dom[j] = nd
                    if not in_stack[j]:
                        stack.append(j)
                        in_stack[j] = 1
            for j in smaller[i]:          # j must stay below some value of i
                nd = dom[j] & below[hi_i]
                if nd != dom[j]:
                    if not nd:
                        return False
                    dom[j] = nd
                    if not in_stack[j]:
                        stack.append(j)
                        in_stack[j] = 1
        return True

    def hidden_singles(dom):
        """Fix values with exactly one home in a row/column.

        Returns (ok, changed_cells)."""
        changed = []
        for unit in units:
            placed = 0
            for i in unit:
                d = dom[i]
                if d & (d - 1) == 0:
                    if placed & d:
                        return False, changed
                    placed |= d
            for v in range(1, n + 1):
                bit = 1 << (v - 1)
                if placed & bit:
                    continue
                spot = -1
                cnt = 0
                for i in unit:
                    if dom[i] & bit:
                        cnt += 1
                        spot = i
                        if cnt > 1:
                            break
                if cnt == 0:
                    return False, changed
                if cnt == 1:
                    dom[spot] = bit
                    changed.append(spot)
        return True, changed

    def full_propagate(dom, stack):
        while True:
            if not propagate(dom, stack):
                return False
            ok, changed = hidden_singles(dom)
            if not ok:
                return False
            if not changed:
                return True
            stack = changed

    def search(dom):
        # MRV: branch on the unfixed cell with fewest candidates.
        best = -1
        best_count = n + 1
        for i in range(nn):
            count = POPCOUNT[dom[i]]
            if 1 < count < best_count:
                best_count = count
                best = i
                if count == 2:
                    break
        if best == -1:
            return dom  # every cell fixed
        cand = dom[best]
        while cand:
            bit = cand & -cand
            cand ^= bit
            nd = dom[:]
            nd[best] = bit
            if full_propagate(nd, [best]):
                result = search(nd)
                if result is not None:
                    return result
        return None

    if not full_propagate(dom, list(range(nn))):
        return False
    result = search(dom)
    if result is None:
        return False
    for i in range(nn):
        grid[i] = result[i].bit_length()
    return True


def solve_batch(data):
    """Parse one batch file's bytes, return the output text."""
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    pos = 0
    t = nums[pos]
    pos += 1
    out_lines = []
    for _ in range(t):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        nn = n * n
        grid = nums[pos:pos + nn]
        pos += nn
        less_pairs = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos], nums[pos + 1], nums[pos + 2], nums[pos + 3]
            pos += 4
            less_pairs.append((r1 * n + c1, r2 * n + c2))
        solve_one(n, grid, less_pairs)
        for r in range(n):
            out_lines.append(" ".join(map(str, grid[r * n:(r + 1) * n])))
    return "\n".join(out_lines) + ("\n" if out_lines else "")


def main():
    if not os.path.isdir(INPUT_DIR):
        return
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for name in sorted(os.listdir(INPUT_DIR)):
        if not name.endswith(".in"):
            continue
        in_path = os.path.join(INPUT_DIR, name)
        if not os.path.isfile(in_path):
            continue
        with open(in_path, "rb") as fh:
            data = fh.read()
        text = solve_batch(data)
        out_path = os.path.join(OUTPUT_DIR, name[:-3] + ".out")
        with open(out_path, "w") as fh:
            fh.write(text)
        os.chmod(out_path, 0o644)


if __name__ == "__main__":
    main()
