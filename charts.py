"""
charts.py
=========
Matplotlib drawing code for the histogram page.

We use matplotlib's `Figure` class directly (not `pyplot`). A Figure is just
an empty canvas that we can draw on and then embed inside a Tkinter window.
This avoids a common problem where pyplot opens its own extra windows.
"""

import numpy as np
from matplotlib.ticker import FuncFormatter

# Colours used for the three channels (also used by the main application).
CHANNEL_COLORS = {"R": "#E5484D", "G": "#2FA84F", "B": "#2F6FED"}
CHANNEL_TITLES = {"R": "Red channel", "G": "Green channel", "B": "Blue channel"}

TEXT_COLOR = "#0F2342"
GRID_COLOR = "#E3E9F3"


def _short_number(value, _position):
    """Axis label helper: 1500 -> '2k', 2500000 -> '2.5M'."""
    if value < 1:
        return ""
    if value >= 1_000_000:
        number, suffix = value / 1_000_000, "M"
    elif value >= 1_000:
        number, suffix = value / 1_000, "k"
    else:
        return f"{int(value)}"
    # Show a decimal only when needed, so 2500 -> '2.5k' (not a rounded '2k') and 5000 -> '5k'.
    if abs(number - round(number)) < 1e-9:
        return f"{int(round(number))}{suffix}"
    return f"{number:.1f}{suffix}"


def _style_axes(ax, title, log_scale):
    """Apply the same clean look to every small graph."""
    ax.set_title(title, fontsize=11, fontweight="bold", color=TEXT_COLOR)
    ax.set_xlim(0, 255)
    ax.set_xticks([0, 64, 128, 192, 255])
    ax.set_xlabel("Intensity (0 = dark, 255 = bright)", fontsize=8.5, color=TEXT_COLOR)
    ax.set_ylabel("Number of pixels", fontsize=8.5, color=TEXT_COLOR)
    ax.tick_params(labelsize=8, colors=TEXT_COLOR)
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if log_scale:
        ax.set_yscale("log")
        ax.set_ylim(bottom=0.8)
    ax.yaxis.set_major_formatter(FuncFormatter(_short_number))


def draw_histograms(fig, histograms, log_scale=False):
    """
    Draw four graphs on `fig`:
        top-left  = Red histogram      top-right    = Green histogram
        bottom-left = Blue histogram   bottom-right = all three combined

    histograms: dict {'R': counts, 'G': counts, 'B': counts}, each 256 numbers.
    """
    fig.clear()
    positions = np.arange(256)

    # --- the three single-channel histograms -------------------------------
    for number, channel in enumerate(("R", "G", "B"), start=1):
        ax = fig.add_subplot(2, 2, number)
        ax.bar(positions, histograms[channel], width=1.0, color=CHANNEL_COLORS[channel])
        _style_axes(ax, CHANNEL_TITLES[channel], log_scale)

    # --- the combined histogram: three see-through layers ------------------
    ax = fig.add_subplot(2, 2, 4)
    for channel in ("R", "G", "B"):
        counts = histograms[channel]
        ax.fill_between(positions, counts, step="mid", alpha=0.35, color=CHANNEL_COLORS[channel])
        ax.step(positions, counts, where="mid", linewidth=1.1,
                color=CHANNEL_COLORS[channel], label=CHANNEL_TITLES[channel].split()[0])
    _style_axes(ax, "Combined RGB", log_scale)
    ax.legend(fontsize=8, frameon=False, loc="upper right")
