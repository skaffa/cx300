"""Minimaal voorbeeld: reageer op de hoorn en de toetsen.

    uv run --with ./ python examples/basic.py
"""
from cx300 import CX300

with CX300() as phone:
    phone.display("Hallo!", "pak de hoorn op")
    phone.set_presence("groen")

    @phone.on("hook_up")
    def opgepakt(ev):
        phone.display("Hoorn op", "")

    @phone.on("hook_down")
    def neergelegd(ev):
        phone.display("Hoorn neer", "")

    @phone.on("*")
    def alles(ev):
        if ev.key:
            phone.set_line(1, f"toets {ev.key}")
        print(ev)

    phone.run()   # Ctrl+C om te stoppen
