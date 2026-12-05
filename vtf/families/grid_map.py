"""Grid maps: shortest path length, cell lookup by coordinate, counting walls in a row."""
from __future__ import annotations

from collections import deque

from PIL import Image, ImageDraw

from ..core import Family, Question, Reject
from ..pil_utils import font, save_png

COLORS = {"wall": (40, 40, 40), "empty": (250, 250, 250), "start": (44, 160, 44), "goal": (214, 39, 40),
          "water": (31, 119, 180)}
COLS = "ABCDEFGHIJKL"


def bfs(grid, start, goal, passable=("empty", "start", "goal")):
    n = len(grid)
    dist = {start: 0}
    dq = deque([start])
    while dq:
        r, c = dq.popleft()
        if (r, c) == goal:
            return dist[(r, c)]
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < n and 0 <= cc < n and (rr, cc) not in dist and grid[rr][cc] in passable:
                dist[(rr, cc)] = dist[(r, c)] + 1
                dq.append((rr, cc))
    return -1


class GridMap(Family):
    name = "grid_map"
    description = "Labelled grid maps with walls, water, a start and a goal."
    qtypes = ("shortest_path", "cell_lookup", "count_walls_row")

    def sample(self, rng, difficulty, trap, overrides=None):
        n = {"easy": 5, "medium": 7, "hard": 9}[difficulty]
        trap_kinds = [rng.choice(["detour", "no_labels_half"])] if trap else []
        dens = {"easy": 0.15, "medium": 0.22, "hard": 0.28}[difficulty]
        for _ in range(200):
            g = [["wall" if rng.random() < dens else "empty" for _ in range(n)] for _ in range(n)]
            if difficulty != "easy":
                for _ in range(rng.randint(1, 3)):
                    g[rng.randrange(n)][rng.randrange(n)] = "water"
            cells = [(r, c) for r in range(n) for c in range(n) if g[r][c] == "empty"]
            s, t = rng.sample(cells, 2)
            g[s[0]][s[1]], g[t[0]][t[1]] = "start", "goal"
            d = bfs(g, s, t)
            manhattan = abs(s[0] - t[0]) + abs(s[1] - t[1])
            if d < 3:
                continue
            if "detour" in trap_kinds and d - manhattan < 4:
                continue
            return {"grid": g, "start": s, "goal": t, "trap_kinds": trap_kinds, "difficulty": difficulty,
                    "labels": "no_labels_half" not in trap_kinds}
        raise Reject("no maze")

    def render(self, p, path):
        n = len(p["grid"])
        cell = min(400 // n, 56)
        ox, oy = (640 - cell * n) // 2, (480 - cell * n) // 2 + 10
        img = Image.new("RGB", (640, 480), (255, 255, 255))
        d = ImageDraw.Draw(img)
        f = font(14, "bold")
        for r in range(n):
            for c in range(n):
                x0, y0 = ox + c * cell, oy + r * cell
                d.rectangle([x0, y0, x0 + cell, y0 + cell], fill=COLORS[p["grid"][r][c]], outline=(160, 160, 160))
                if p["grid"][r][c] in ("start", "goal"):
                    d.text((x0 + cell / 2, y0 + cell / 2), "S" if p["grid"][r][c] == "start" else "G",
                           fill=(255, 255, 255), font=font(int(cell * 0.45), "bold"), anchor="mm")
        for k in range(n):
            if p["labels"] or k % 2 == 0:
                d.text((ox + k * cell + cell / 2, oy - 12), COLS[k], fill=(0, 0, 0), font=f, anchor="mm")
                d.text((ox - 14, oy + k * cell + cell / 2), str(k + 1), fill=(0, 0, 0), font=f, anchor="mm")
        d.text((320, 470), "S = start, G = goal, black = wall, blue = water (impassable)", fill=(80, 80, 80),
               font=font(12), anchor="mm")
        save_png(img, path)
        # Trace: read every cell back from the image by sampling a pixel near the cell corner.
        px = img.load()
        inv = {v: k for k, v in COLORS.items()}
        read = []
        for r in range(n):
            row = []
            for c in range(n):
                rgb = px[ox + c * cell + 4, oy + r * cell + 4]
                row.append(inv.get(rgb, "?"))
            read.append(row)
        return {"grid_read": read, "cell_px": cell}

    def pick_qtype(self, p, rng):
        if "detour" in p["trap_kinds"]:
            return "shortest_path"
        if "no_labels_half" in p["trap_kinds"]:
            return "cell_lookup"
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        g, n = p["grid"], len(p["grid"])
        if qtype == "shortest_path":
            return Question(qtype, "Moving one cell at a time up, down, left or right, and never entering walls or "
                            "water, what is the minimum number of moves from S to G?",
                            bfs(g, tuple(p["start"]), tuple(p["goal"])), "int")
        if qtype == "cell_lookup":
            r, c = rng.randrange(n), rng.randrange(n)
            if "no_labels_half" in p["trap_kinds"]:
                c = rng.choice([k for k in range(n) if k % 2 == 1])
            return Question(qtype, f"What is in cell {COLS[c]}{r + 1}? Answer with one word: wall, water, empty, "
                            "start or goal.", g[r][c], "label", {}, ["wall", "water", "empty", "start", "goal"],
                            {"cell": f"{COLS[c]}{r + 1}"})
        if qtype == "count_walls_row":
            r = rng.randrange(n)
            return Question(qtype, f"How many black wall cells are in row {r + 1}?", sum(x == "wall" for x in g[r]),
                            "int", {}, None, {"row": r})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        g = trace["grid_read"]
        n = len(g)
        if qtype == "shortest_path":
            s = next((r, c) for r in range(n) for c in range(n) if g[r][c] == "start")
            t = next((r, c) for r in range(n) for c in range(n) if g[r][c] == "goal")
            return bfs(g, s, t)
        if qtype == "cell_lookup":
            c, r = COLS.index(q["cell"][0]), int(q["cell"][1:]) - 1
            return g[r][c]
        if qtype == "count_walls_row":
            return sum(x == "wall" for x in g[q["row"]])
        raise ValueError(qtype)
