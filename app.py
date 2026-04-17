import tkinter as tk

from models import default_bundle
from engine import ExamSchedulerEngine
from storage import JsonStorage
from ui import ExamSchedulerUI

def main():
    storage = JsonStorage("exam_scheduler_data.json")
    bundle = storage.load()

    if bundle is None:
        bundle = default_bundle()

    engine = ExamSchedulerEngine(bundle)

    root = tk.Tk()
    ExamSchedulerUI(root, engine, storage)
    root.mainloop()

if __name__ == "__main__":
    main()