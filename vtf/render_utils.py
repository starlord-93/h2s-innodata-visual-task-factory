"""Shared helpers for rendering: fixed-size matplotlib figures, pixel mapping, name pools."""
from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import colors as mcolors  # noqa: E402

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "svg.hashsalt": "vtf",
    "axes.spines.top": False,
    "axes.spines.right": False,
})

W, H, DPI = 6.4, 4.8, 100  # 640 x 480 px

FONT_PATH = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf", "DejaVuSans.ttf")
FONT_BOLD = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf", "DejaVuSans-Bold.ttf")
FONT_MONO = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf", "DejaVuSansMono.ttf")


def new_fig(w: float = W, h: float = H):
    fig, ax = plt.subplots(figsize=(w, h), dpi=DPI)
    return fig, ax


def save(fig, path: str) -> None:
    # No tight bbox: pixel coordinates in the trace must match the saved image.
    fig.savefig(path, dpi=DPI, metadata={"Software": None})
    plt.close(fig)


def to_px(fig, ax, x: float, y: float) -> tuple[float, float]:
    """Data coordinates -> image pixel coordinates (origin top-left)."""
    fig.canvas.draw()
    dx, dy = ax.transData.transform((x, y))
    return float(dx), float(fig.bbox.height - dy)


def hex_color(c) -> str:
    return mcolors.to_hex(c)


# Clearly distinct colours, named so questions can refer to them.
NAMED_COLORS = {
    "red": "#d62728", "blue": "#1f77b4", "green": "#2ca02c", "orange": "#ff7f0e",
    "purple": "#9467bd", "brown": "#8c564b", "pink": "#e377c2", "gray": "#7f7f7f",
    "olive": "#bcbd22", "cyan": "#17becf", "black": "#222222", "yellow": "#f2c80f",
}
# Pairs that look alike: used only by trap scenes.
CONFUSABLE = [("red", "orange"), ("blue", "cyan"), ("green", "olive"), ("pink", "purple")]

DOMAINS = [
    ("Fruit sales", "Units sold", ["Apple", "Banana", "Cherry", "Grape", "Kiwi", "Lemon", "Mango", "Orange",
                                   "Papaya", "Peach", "Pear", "Plum", "Guava", "Fig", "Lime", "Melon", "Date", "Berry"]),
    ("Revenue by region", "Revenue ($k)", ["North", "South", "East", "West", "Central", "Coastal", "Delta",
                                           "Highland", "Island", "Lakeside", "Metro", "Prairie", "Valley",
                                           "Harbor", "Summit", "Ridge", "Canyon", "Bay"]),
    ("Website visits", "Visits (thousands)", ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]),
    ("Team scores", "Points", ["Lions", "Tigers", "Bears", "Wolves", "Eagles", "Hawks", "Sharks", "Falcons",
                               "Ravens", "Cobras", "Bulls", "Rhinos", "Owls", "Foxes", "Otters", "Bison",
                               "Pumas", "Lynx"]),
    ("Energy output by plant", "Output (MWh)", ["Plant A", "Plant B", "Plant C", "Plant D", "Plant E",
                                                "Plant F", "Plant G", "Plant H", "Plant J", "Plant K",
                                                "Plant L", "Plant M", "Plant N", "Plant P", "Plant Q",
                                                "Plant R", "Plant S", "Plant T"]),
    ("Support tickets by product", "Tickets", ["Atlas", "Beacon", "Comet", "Drift", "Ember", "Flux", "Glide",
                                               "Halo", "Ion", "Jade", "Krypton", "Lumen", "Nova", "Orbit",
                                               "Pulse", "Quill", "Rally", "Sable"]),
]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
