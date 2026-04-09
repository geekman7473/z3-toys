import time
from z3 import *

ROWS, COLS = 6, 10

def parse_piece(bitmap_str):
    cells = []
    for r, line in enumerate(bitmap_str.strip().split("\n")):
        for c, ch in enumerate(line.strip()):
            if ch == "1":
                cells.append((r, c))
    return cells

piece_bitmaps = [
    "101\n111",
    "100\n100\n111",
    "1100\n0111",
    "1111\n0010",
    "010\n111\n010",
    "1\n1\n1\n1\n1",
    "110\n010\n011",
    "1000\n1111",
    "100\n111\n010",
    "111\n010\n010",
    "011\n110\n100",
    "01\n11\n11",
]

PIECE_LABELS = "ABCDEFGHIJKLMNOP"

pieces = [parse_piece(b) for b in piece_bitmaps]

def normalize(cells):
    min_r = min(r for r, c in cells)
    min_c = min(c for r, c in cells)
    return frozenset((r - min_r, c - min_c) for r, c in cells)

def orientations(cells):
    seen = set()
    results = []
    current = list(cells)
    for _ in range(4):
        for variant in [current, [(r, -c) for r, c in current]]:
            n = normalize(variant)
            if n not in seen:
                seen.add(n)
                results.append(sorted(n))
        current = [(c, -r) for r, c in current]
    return results

def valid_placements(piece_cells, rows, cols):
    placements = []
    for orient in orientations(piece_cells):
        max_r = max(r for r, c in orient)
        max_c = max(c for r, c in orient)
        for br in range(rows - max_r):
            for bc in range(cols - max_c):
                placements.append(tuple((r + br, c + bc) for r, c in orient))
    return placements

# Pre-compute all valid placements per piece (both cell lists and bitmasks for display)
all_placements = []
all_masks = []
for i, piece in enumerate(pieces):
    plcs = valid_placements(piece, ROWS, COLS)
    all_placements.append(plcs)
    masks = []
    for p in plcs:
        mask = 0
        for r, c in p:
            mask |= 1 << (r * COLS + c)
        masks.append(mask)
    all_masks.append(masks)
    print(f"Piece {PIECE_LABELS[i]}: {len(plcs)} valid placements ({len(orientations(piece))} orientations)")

# Bool variable for each (piece, placement_index)
placement_vars = []
for i, plcs in enumerate(all_placements):
    placement_vars.append([Bool(f"p{i}_{j}") for j in range(len(plcs))])

s = Solver()

# Each piece placed exactly once
for i, pvars in enumerate(placement_vars):
    s.add(PbEq([(v, 1) for v in pvars], 1))

# Each cell covered by exactly one piece
cell_to_vars = {}
for i, plcs in enumerate(all_placements):
    for j, placement in enumerate(plcs):
        for r, c in placement:
            cell_to_vars.setdefault((r, c), []).append(placement_vars[i][j])

for (r, c), cvars in cell_to_vars.items():
    s.add(PbEq([(v, 1) for v in cvars], 1))

# Enumerate all solutions
print("\nSearching for solutions...")
start = time.perf_counter()
count = 0

while s.check() == sat:
    count += 1
    m = s.model()

    print(f"\nSolution {count} ({time.perf_counter() - start:.1f}s elapsed):")

    grid = [["." for _ in range(COLS)] for _ in range(ROWS)]
    block_clause = []
    for i, (pvars, masks) in enumerate(zip(placement_vars, all_masks)):
        for j, (v, mask) in enumerate(zip(pvars, masks)):
            if is_true(m[v]):
                block_clause.append(v)
                for r in range(ROWS):
                    for c in range(COLS):
                        if mask & (1 << (r * COLS + c)):
                            grid[r][c] = PIECE_LABELS[i]

    for row in grid:
        print(" ".join(row))

    # Block this solution
    s.add(Not(And(block_clause)))

elapsed = time.perf_counter() - start
print(f"\n{count} solution(s) found in {elapsed:.1f}s")
