"""Reading text in images: codes with confusable characters, rotation and noise; character counting."""
from __future__ import annotations

from PIL import Image, ImageDraw

from ..core import Family, Question, Reject
from ..pil_utils import font, save_png

SAFE = "ACDEFHJKLMNPRTUVWXY34679"
CONFUSABLE = "0O1I5S8B2Z"


class OcrText(Family):
    name = "ocr_text"
    description = "Serial codes and labels drawn as images, with rotation, noise and look-alike characters."
    qtypes = ("read_code", "count_char")

    def sample(self, rng, difficulty, trap, overrides=None):
        length = {"easy": 5, "medium": 7, "hard": 9}[difficulty]
        trap_kinds = rng.sample(["confusable", "rotation", "noise"], k=rng.choice([1, 2])) if trap else []
        alphabet = SAFE + (CONFUSABLE if "confusable" in trap_kinds else "")
        code = "".join(rng.choice(alphabet) for _ in range(length))
        if "confusable" in trap_kinds and not any(c in CONFUSABLE for c in code):
            code = code[:-2] + rng.choice("0O") + rng.choice("1I")
        groups = [code[i:i + 3] for i in range(0, len(code), 3)] if difficulty != "easy" else [code]
        return {"code": code, "display": "-".join(groups), "label": rng.choice(["SERIAL NO.", "BATCH", "ORDER ID",
                                                                               "TICKET", "LOT"]),
                "angle": rng.uniform(-14, 14) if "rotation" in trap_kinds else 0.0,
                "noise_lines": rng.randint(6, 12) if "noise" in trap_kinds else (2 if difficulty == "hard" else 0),
                "font": rng.choice(["mono", "bold", "regular"]), "size": {"easy": 56, "medium": 46, "hard": 40}[difficulty],
                "fg": rng.choice([(20, 20, 20), (30, 50, 110), (90, 20, 20)]), "trap_kinds": trap_kinds,
                "difficulty": difficulty, "noise_seed": rng.randint(0, 10**6)}

    def render(self, p, path):
        import random as _r
        nr = _r.Random(p["noise_seed"])
        layer = Image.new("RGBA", (600, 200), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle([5, 5, 595, 195], radius=16, fill=(250, 248, 240, 255), outline=(120, 120, 120, 255), width=3)
        d.text((24, 22), p["label"], font=font(20, "bold"), fill=(110, 110, 110, 255))
        f = font(p["size"], p["font"])
        d.text((300, 118), p["display"], font=f, fill=p["fg"] + (255,), anchor="mm")
        bbox = d.textbbox((300, 118), p["display"], font=f, anchor="mm")
        # Per-character boxes as drawn, so the trace holds the exact glyph sequence.
        glyphs = []
        x = d.textbbox((300, 118), p["display"], font=f, anchor="mm")[0]
        for ch in p["display"]:
            w = d.textlength(ch, font=f)
            glyphs.append({"ch": ch, "x0": round(x, 1), "x1": round(x + w, 1)})
            x += w
        for _ in range(p["noise_lines"]):
            y0, y1 = nr.uniform(60, 180), nr.uniform(60, 180)
            d.line([(nr.uniform(10, 200), y0), (nr.uniform(400, 590), y1)], fill=(140, 140, 140, 255), width=1)
        layer = layer.rotate(p["angle"], resample=Image.BICUBIC, expand=False)
        img = Image.new("RGB", (640, 480), (255, 255, 255))
        img.paste(layer, (20, 140), layer)
        save_png(img, path)
        fits = bbox[0] >= 15 and bbox[2] <= 585
        return {"glyphs": glyphs, "text_fits": fits, "text_bbox": list(bbox)}

    def pick_qtype(self, p, rng):
        return "read_code" if p["trap_kinds"] or rng.random() < 0.7 else "count_char"

    def ask(self, p, trace, rng, qtype):
        if not trace["text_fits"]:
            raise Reject("text too wide")
        if qtype == "read_code":
            hint = " Ignore the dashes." if "-" in p["display"] else ""
            noun = {"SERIAL NO.": "serial number", "BATCH": "batch code", "ORDER ID": "order ID", "TICKET": "ticket code",
                    "LOT": "lot number"}[p["label"]]
            return Question(qtype, f"What is the {noun} printed on the label? Give the exact "
                            f"characters.{hint}", p["code"], "text")
        if qtype == "count_char":
            ch = rng.choice(p["code"])
            return Question(qtype, f"How many times does the character '{ch}' appear in the code on the label?",
                            p["code"].count(ch), "int", {}, None, {"ch": ch})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        text = "".join(g["ch"] for g in trace["glyphs"] if g["ch"] != "-")
        if qtype == "read_code":
            return text
        if qtype == "count_char":
            return text.count(q["ch"])
        raise ValueError(qtype)
