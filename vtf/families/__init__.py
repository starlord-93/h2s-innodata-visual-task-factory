"""Registry of task families."""
from .bar_chart import BarChart
from .calendar_view import CalendarView
from .clock import Clock
from .counting import Counting
from .grid_map import GridMap
from .line_chart import LineChart
from .ocr_text import OcrText
from .pie_chart import PieChart
from .scatter_plot import ScatterPlot
from .spatial import Spatial
from .table import Table

_ALL = [BarChart(), LineChart(), PieChart(), ScatterPlot(), Table(), Counting(), Clock(), Spatial(), GridMap(),
        OcrText(), CalendarView()]

FAMILIES = {f.name: f for f in _ALL}
