"""Live level meter on the CX300 display: your voice (top) and the other side (bottom).

    uv run --with ./ python examples/vu_meter.py [--bar]
    (or simply: cx300 vu)
"""
from cx300 import vu

vu.main()
