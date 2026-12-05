"""Analog clocks: read the time, with numeral styles, missing ticks and near-hour traps."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from ..core import Family, Question, Reject
from ..pil_utils import font, save_png

ROMAN = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
CX, CY, R = 320, 240, 200


def hand_end(angle_deg: float, length: float) -> tuple:
    a = math.radians(angle_deg - 90)
    return CX + length * math.cos(a), CY + length * math.sin(a)


class Clock(Family):
    name = "clock"
    description = "Analog clock faces with known hand angles."
    qtypes = ("read_time", "minutes_until_hour")

    def sample(self, rng, difficulty, trap, overrides=None):
        trap_kinds = [rng.choice(["near_hour", "similar_hands", "second_hand"])] if trap else []
        hour = rng.randint(1, 12)
        if difficulty == "easy":
            minute = rng.randrange(0, 60, 5)
        else:
            minute = rng.randint(0, 59)
        if "near_hour" in trap_kinds:
            minute = rng.randint(52, 58)
        numerals = {"easy": "arabic", "medium": rng.choice(["arabic", "roman"]), "hard": rng.choice(["roman", "none"])}[difficulty]
        return {"hour": hour, "minute": minute, "second": rng.randint(0, 59), "numerals": numerals,
                "minute_ticks": difficulty != "hard", "trap_kinds": trap_kinds, "difficulty": difficulty,
                "face": rng.choice(["#ffffff", "#fdf6e3", "#eef3f8"]),
                "hand_color": rng.choice(["#222222", "#1f3b73", "#5a2d0c"])}

    def render(self, p, path):
        img = Image.new("RGB", (640, 480), (255, 255, 255))
        d = ImageDraw.Draw(img)
        d.ellipse([CX - R, CY - R, CX + R, CY + R], fill=p["face"], outline="#333333", width=6)
        for i in range(60):
            if i % 5 and not p["minute_ticks"]:
                continue
            a = math.radians(i * 6 - 90)
            r0 = R - (22 if i % 5 == 0 else 12)
            d.line([(CX + r0 * math.cos(a), CY + r0 * math.sin(a)), (CX + (R - 6) * math.cos(a), CY + (R - 6) * math.sin(a))],
                   fill="#333333", width=4 if i % 5 == 0 else 2)
        if p["numerals"] != "none":
            f = font(30 if p["numerals"] == "arabic" else 24, "bold")
            for k in range(12):
                label = str(12 if k == 0 else k) if p["numerals"] == "arabic" else ROMAN[k]
                x, y = hand_end(k * 30, R - 50)
                d.text((x, y), label, fill="#666666", font=f, anchor="mm")
        m_angle = p["minute"] * 6 + p["second"] * 0.1 * (1 if "second_hand" in p["trap_kinds"] else 0)
        h_angle = (p["hour"] % 12) * 30 + p["minute"] * 0.5
        similar = "similar_hands" in p["trap_kinds"]
        hl, ml = (R * 0.62, R * 0.72) if similar else (R * 0.5, R * 0.8)
        hw, mw = (8, 7) if similar else (12, 6)
        d.line([(CX, CY), hand_end(h_angle, hl)], fill=p["hand_color"], width=hw)
        d.line([(CX, CY), hand_end(m_angle, ml)], fill=p["hand_color"], width=mw)
        if "second_hand" in p["trap_kinds"]:
            d.line([(CX, CY), hand_end(p["second"] * 6, R * 0.85)], fill="#d62728", width=2)
        d.ellipse([CX - 9, CY - 9, CX + 9, CY + 9], fill=p["hand_color"])
        save_png(img, path)
        # Trace: re-measure each hand angle from the pixels by scanning a ring around the centre.
        ring = lambda frac: self._dark_angles(img, frac * R, p["hand_color"])  # noqa: E731
        trace = {"hour_angle": round(h_angle, 2), "minute_angle": round(m_angle, 2),
                 "hour_len": hl, "minute_len": ml,
                 "minute_angles_seen_outer": ring((hl + ml) / 2 / R),
                 "angles_seen_inner": ring(0.3)}
        return trace

    @staticmethod
    def _dark_angles(img, radius, color_hex):
        target = tuple(int(color_hex[i:i + 2], 16) for i in (1, 3, 5))
        px = img.load()
        hits = []
        for k in range(720):
            a = math.radians(k / 2 - 90)
            x, y = CX + radius * math.cos(a), CY + radius * math.sin(a)
            c = px[int(round(x)), int(round(y))]
            if sum(abs(u - v) for u, v in zip(c, target)) < 40:
                hits.append(k / 2)
        # group adjacent hits into blobs and return blob centres
        blobs, cur = [], []
        for h in hits:
            if cur and h - cur[-1] > 1.0:
                blobs.append(cur)
                cur = []
            cur.append(h)
        if cur:
            blobs.append(cur)
        if len(blobs) > 1 and blobs[0][0] == 0.0 and blobs[-1][-1] >= 359.5:
            blobs[0] = [b - 360 for b in blobs[-1]] + blobs[0]
            blobs.pop()
        return [round((sum(b) / len(b)) % 360, 2) for b in blobs]

    def pick_qtype(self, p, rng):
        return "read_time" if p["trap_kinds"] or rng.random() < 0.75 else "minutes_until_hour"

    def ask(self, p, trace, rng, qtype):
        if len(trace["minute_angles_seen_outer"]) != 1 or not 1 <= len(trace["angles_seen_inner"]) <= 2:
            raise Reject("hands not isolated")
        if qtype == "read_time":
            tol = {"minutes": 0 if p["difficulty"] == "easy" and not p["trap_kinds"] else 1}
            return Question(qtype, "What time does the clock show? Answer in H:MM format (12-hour clock).",
                            f"{p['hour']}:{p['minute']:02d}", "time", tol)
        if qtype == "minutes_until_hour":
            if p["minute"] == 0:
                raise Reject("already on the hour")
            return Question(qtype, "How many minutes are left until the next full hour on this clock?",
                            60 - p["minute"], "int", {"abs": 1 if p["difficulty"] != "easy" else 0})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        # Minute from the outer ring, which only the minute hand reaches.
        m_ang = trace["minute_angles_seen_outer"][0]
        minute = int(round(m_ang / 6)) % 60
        # Hour from the drawn hour angle, corrected by the minute (the hour hand moves between numerals).
        inner = trace["angles_seen_inner"]
        if len(inner) >= 2:
            h_ang = max(inner, key=lambda a: min(abs(a - m_ang), 360 - abs(a - m_ang)))
        else:
            h_ang = inner[0]
        hour = int(math.floor((h_ang - minute * 0.5) / 30 + 0.5)) % 12 or 12
        if qtype == "read_time":
            return f"{hour}:{minute:02d}"
        if qtype == "minutes_until_hour":
            return 60 - minute
        raise ValueError(qtype)
