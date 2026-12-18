"""
dog_breeds.py — Perry's dog breed picker.

Opens a small window with 50 breeds: search, filter by group, and the
characteristics of the one you pick. Reads the same data file the virtual
office's dog trainer uses (office/static/dog_breeds.json), so there is one
list to keep up to date.

Runs as its own process (python -m perry.dog_breeds) so its window never
shares the HUD's Tk loop.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_PERRY_ROOT = os.path.dirname(_HERE)
_LAUNCHER_ROOT = os.path.dirname(_PERRY_ROOT)
# the office folder on the PC, the website repo's copy, or the one inside the installer
DATA_PATHS = [os.path.join(_LAUNCHER_ROOT, "office", "static", "dog_breeds.json"),
              os.path.join(_LAUNCHER_ROOT, "dog_breeds.json"),
              os.path.join(_PERRY_ROOT, "dog_breeds.json")]
DATA_PATH = next((p for p in DATA_PATHS if os.path.isfile(p)), DATA_PATHS[0])
RATINGS = [("energy", "Energy"), ("trainability", "Trainability"),
           ("grooming", "Grooming need"), ("shedding", "Shedding"),
           ("good_with_kids", "Good with kids")]
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def load_breeds(path: str = DATA_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["breeds"]


def open_picker(_text: str = "") -> str:
    """Launch the picker window in its own process; returns what Perry says."""
    if not os.path.isfile(DATA_PATH):
        return "I can't find the dog breed list."
    from perry import bundled
    subprocess.Popen(bundled.command("dogs"), cwd=_PERRY_ROOT,
                     creationflags=_NO_WINDOW,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return "Opening the dog breed picker."


def _run_window() -> None:
    import tkinter as tk
    from tkinter import ttk

    breeds = load_breeds()
    groups = ["All groups"] + sorted({b["group"] for b in breeds})

    root = tk.Tk()
    root.title("Perry · Dog breeds")
    root.configure(bg="#04070d")
    root.geometry("640x460")
    fg, muted, accent, panel = "#cfefff", "#5b7a86", "#22d3ee", "#0b1520"

    top = tk.Frame(root, bg="#04070d")
    top.pack(fill="x", padx=12, pady=(12, 6))
    search = tk.Entry(top, bg=panel, fg=fg, insertbackground=fg, relief="flat")
    search.pack(side="left", fill="x", expand=True, ipady=4)
    group_var = tk.StringVar(value=groups[0])
    ttk.Combobox(top, textvariable=group_var, values=groups, state="readonly",
                 width=16).pack(side="left", padx=(8, 0))

    body = tk.Frame(root, bg="#04070d")
    body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    listbox = tk.Listbox(body, bg=panel, fg=fg, selectbackground=accent,
                         selectforeground="#04070d", relief="flat", width=26,
                         activestyle="none", font=("Segoe UI", 10))
    listbox.pack(side="left", fill="y")
    detail = tk.Text(body, bg=panel, fg=fg, relief="flat", wrap="word",
                     font=("Segoe UI", 10), padx=12, pady=10, width=40)
    detail.pack(side="left", fill="both", expand=True, padx=(10, 0))
    detail.configure(state="disabled")

    shown: list[dict] = []

    def fill_list(*_):
        q = search.get().strip().lower()
        g = group_var.get()
        shown[:] = [b for b in breeds
                    if (g == "All groups" or b["group"] == g)
                    and (not q or q in b["name"].lower())]
        listbox.delete(0, "end")
        for b in shown:
            listbox.insert("end", f'{b["name"]}  ({b["size"]})')
        if shown:
            listbox.selection_set(0)
            show(shown[0])
        else:
            show(None)

    def show(b: dict | None) -> None:
        detail.configure(state="normal")
        detail.delete("1.0", "end")
        if b is None:
            detail.insert("end", "No breed matches.")
        else:
            detail.insert("end", b["name"] + "\n", "title")
            detail.insert("end", f'{b["group"]} · {b["origin"]} · {b["size"]}\n')
            detail.insert("end", f'{b["weight_kg"]} kg · lives {b["lifespan_years"]} years\n\n')
            detail.insert("end", b["temperament"] + "\n\n")
            for key, label in RATINGS:
                n = int(b[key])
                detail.insert("end", f"{label:<15}{'█' * n}{'░' * (5 - n)}  {n}/5\n")
            detail.insert("end", "\nRatings are rough guides; individual dogs vary.")
        detail.configure(state="disabled")

    def on_select(_event=None) -> None:
        sel = listbox.curselection()
        if sel:
            show(shown[sel[0]])

    detail.tag_configure("title", font=("Segoe UI", 14, "bold"), foreground=accent)
    search.bind("<KeyRelease>", fill_list)
    group_var.trace_add("write", fill_list)
    listbox.bind("<<ListboxSelect>>", on_select)
    root.bind("<Escape>", lambda _e: root.destroy())
    fill_list()
    search.focus_set()
    root.mainloop()


if __name__ == "__main__":
    _run_window()
