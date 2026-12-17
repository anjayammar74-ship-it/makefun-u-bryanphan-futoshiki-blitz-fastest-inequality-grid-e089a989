# Futoshiki Blitz — bitmask domain-propagation + MRV solver, 32×N=8 batch in ~0.11 s

![make.fun competition](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)
![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/anjayammar74-ship-it/makefun-u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/anjayammar74-ship-it/makefun-u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/reward.svg)

Entry for the make.fun bounty
[Futoshiki Blitz: Fastest Inequality Grid Solver](https://make.fun/c/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989).

`main.py` (Python 3, standard library only) reads every `/input/<id>.in`
batch file and writes the solved grids to `/output/<id>.out` (mode 0644,
nothing on stdout). Input: `T`, then per puzzle `N K` (4 ≤ N ≤ 8),
N grid lines (0 = empty), then K lines `r1 c1 r2 c2` (0-based) meaning
`grid[r1][c1] < grid[r2][c2]`. Output: N space-separated lines per puzzle,
puzzles back to back.

## Algorithm

- Per-cell candidate domain as a bitmask.
- Propagation to a fixed point before guessing: singleton values removed
  from row/column peers; inequality bound arc-consistency
  (`a < b` ⇒ `a` loses values ≥ max(dom b), `b` loses values ≤ min(dom a),
  which subsumes static chain bounds); hidden singles per row/column.
- Branching only when propagation stalls: MRV (fewest candidates first),
  domains copied per node.

## Measured locally

- Batch of 32 sparse N=8 puzzles (0 givens, 112 inequalities):
  112–129 ms end to end including interpreter start; median 1.05 ms/puzzle.
- Kit public examples verified token-for-token against the reference
  outputs (ex1-brief, ex2-edges, p1-practice ~15 ms in-process).

## License

MIT — see [LICENSE](LICENSE).
