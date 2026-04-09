import json
import re
import sys
import urllib.request
import argparse
from itertools import chain


from z3 import *

def fetch_nyt_puzzle(difficulty):
    url = f"https://www.nytimes.com/puzzles/sudoku/{difficulty}"
    html = urllib.request.urlopen(url).read().decode()
    match = re.search(r'window\.gameData\s*=\s*(\{.*?\})\s*;?\s*<', html, re.DOTALL)
    if not match:
        raise RuntimeError("Could not find puzzle data on page")
    data = json.loads(match.group(1))
    flat = data[difficulty]["puzzle_data"]["puzzle"]
    return [flat[i*9:(i+1)*9] for i in range(9)]

def load_sdk_file(path):
    board = []
    with open(path, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            row = [int(ch) if ch.isdigit() else 0 for ch in line[:9]]
            board.append(row)
    if len(board) != 9 or any(len(r) != 9 for r in board):
        raise ValueError(f"Invalid puzzle format in {path}")
    return board

def pretty_print(board):
    for i in range(9):
        if i == 3 or i == 6:
            print("-" * 21)
        for j in range(9):
            if j == 3 or j == 6:
                print("| ", end="")
            print(board[i][j] if board[i][j] != 0 else ".", end=" ")
        print()

# Parse command line
parser = argparse.ArgumentParser(description="Solve a Sudoku puzzle from the New York Times.")
parser.add_argument("difficulty", nargs='?', choices=["easy", "medium", "hard"], help="Difficulty level of the puzzle to fetch")
parser.add_argument("-f", "--file", help="Path to an .sdk puzzle file")
parser.add_argument("-q", "--quiet", action="store_true", help="Only print the number of solutions found")
args = parser.parse_args()

if args.file:
    puzzle = load_sdk_file(args.file)
elif args.difficulty:
    puzzle = fetch_nyt_puzzle(args.difficulty)
else:
    parser.error("Provide either a difficulty level or --file path")

if not args.quiet:
    print("Fetched puzzle:" )
    pretty_print(puzzle)

s = Solver()


# NB. Instead of using just normal ints, we can use BitVec which improves performance 
# quite a bit since it can be more directly translated into the underlying SAT
cells = [[BitVec(f"cell_{i}_{j}", 4) for j in range(9)] for i in range(9)]

# First add constraints for rows and columns
for r in range(9):
    s.add(Distinct(*cells[r]))

for c in range(9):
    s.add(Distinct([cells[i][c] for i in range(9)]))

# Add constraint for squares
for start_r in [0, 3, 6]:
    for start_c in [0, 3, 6]:
        square_cells = [[cells[start_r + r][start_c + c] for c in range(3)] for r in range(3)]
        flattened = list(chain.from_iterable(square_cells))
        s.add(Distinct(*flattened))

# Also add constraints for anything in the game board
# only values 1-9
for i in range(9):
    for j in range(9):
        if puzzle[i][j] != 0:
            s.add(cells[i][j] == puzzle[i][j])
        else:
            s.add(UGT(cells[i][j], 0))
            s.add(ULT(cells[i][j], 10))

import time
start = time.perf_counter()
count = 0
while s.check() == sat:
    count += 1
    m = s.model()
    solution = [[m[cells[i][j]].as_long() for j in range(9)] for i in range(9)]
    if not args.quiet:
        print(f"\nSolution {count}:")
        pretty_print(solution)

    # Block this solution and search for another
    s.add(Or([cells[i][j] != m[cells[i][j]] for i in range(9) for j in range(9)]))

elapsed_ms = (time.perf_counter() - start) * 1000
if args.quiet:
    print(count)
else:
    print(f"\n{count} solution(s) found ({elapsed_ms:.1f} ms)")


