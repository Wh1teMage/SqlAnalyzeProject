import os
import subprocess
from pathlib import Path
from tkinter import messagebox


def start_interface():
    result = subprocess.run(
        ["cmd.exe", "/d", "/c", "run.cmd", "--gui"],
        cwd=Path(__file__).parent,
        creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    if result.returncode:
        messagebox.showerror(
            "Не удалось запустить лабораторию",
            result.stdout.decode("utf-8", errors="replace")[-1400:],
        )


if __name__ == "__main__":
    start_interface()
