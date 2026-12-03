"""Builds DEADLOCK_Arena_Lab_Colab.ipynb from the one-file-per-cell sources in cells/.

Filenames sort into run order: NN_title.md becomes markdown, NN_title.py becomes a code cell.
Keeping cells as plain files means each one can be syntax-checked on its own instead of living
escaped inside a Python string here.

    python3 colab/make_notebook.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CELL_DIR = os.path.join(HERE, "cells")
OUT = os.path.join(HERE, "DEADLOCK_Arena_Lab_Colab.ipynb")


def lines_of(text):
    """Notebook source is a list of lines, each keeping its own newline; last line has none."""
    parts = text.split("\n")
    out = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        out.append(parts[-1])
    return out


def assemble():
    cells = []
    for name in sorted(os.listdir(CELL_DIR)):
        if not name.endswith((".py", ".md")):
            continue
        with open(os.path.join(CELL_DIR, name), encoding="utf-8") as handle:
            text = handle.read().strip("\n")
        source = lines_of(text)
        if name.endswith(".md"):
            cells.append({"cell_type": "markdown", "metadata": {}, "source": source})
        else:
            cells.append({"cell_type": "code", "execution_count": None,
                          "metadata": {}, "outputs": [], "source": source})
    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {"name": "DEADLOCK_Arena_Lab_Colab", "provenance": []},
            "kernelspec": {"display_name": "Python 3", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "cells": cells,
    }
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(notebook, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    code = sum(1 for c in cells if c["cell_type"] == "code")
    print("wrote %s (%d cells, %d code)" % (OUT, len(cells), code))


if __name__ == "__main__":
    assemble()
