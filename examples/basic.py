"""Minimal example: react to the handset and the keys.

    uv run --with ./ python examples/basic.py
"""
from cx300 import CX300

with CX300() as phone:
    phone.display("Hello!", "lift the handset")
    phone.set_presence("green")

    @phone.on("hook_up")
    def picked_up(ev):
        phone.display("Off hook", "")

    @phone.on("hook_down")
    def hung_up(ev):
        phone.display("On hook", "")

    @phone.on("*")
    def everything(ev):
        if ev.key:
            phone.set_line(1, f"key {ev.key}")
        print(ev)

    phone.run()   # Ctrl+C to stop
