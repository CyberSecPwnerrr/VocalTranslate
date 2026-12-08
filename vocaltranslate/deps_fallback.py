import queue
import threading

from . import deps

MESSAGE = (
    "HEY! You have not installed the requirements yet.\n\n"
    "The window toolkit (PyQt6) is missing, so the app cannot open. "
    "Download it now. The other requirements are offered right after."
)


def console(package):
    print(MESSAGE)
    try:
        answer = input("Download %s now? [y/n] " % package.title)
    except Exception:
        return False
    if answer.strip().lower() not in ("y", "yes"):
        return False
    try:
        deps.install(package, print)
    except Exception as exc:
        print(exc)
        return False
    return deps.present(package)


def bootstrap():
    package = deps.get("pyqt")
    try:
        import tkinter
        from tkinter import ttk
    except Exception:
        return console(package)
    root = tkinter.Tk()
    root.title("VocalTranslate")
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=24)
    frame.pack()
    ttk.Label(frame, text=MESSAGE, wraplength=430, justify="left").pack(anchor="w")
    status = tkinter.StringVar(value="")
    ttk.Label(frame, textvariable=status, wraplength=430, justify="left").pack(anchor="w", pady=(12, 12))
    row = ttk.Frame(frame)
    row.pack(fill="x")
    box = queue.Queue()
    result = {"ok": False}
    go = ttk.Button(row, text="Download %s (%s)" % (package.title, package.size))
    quit_button = ttk.Button(row, text="Quit", command=root.destroy)
    quit_button.pack(side="right")
    go.pack(side="right", padx=(0, 8))

    def work():
        try:
            deps.install(package, lambda text: box.put(("status", text)))
            box.put(("done", ""))
        except Exception as exc:
            box.put(("error", str(exc)))

    def start():
        go.state(["disabled"])
        threading.Thread(target=work, daemon=True).start()

    def poll():
        try:
            while True:
                kind, text = box.get_nowait()
                if kind == "status":
                    status.set(text)
                elif kind == "done":
                    result["ok"] = deps.present(package)
                    root.destroy()
                    return
                else:
                    status.set(text)
                    go.state(["!disabled"])
        except queue.Empty:
            pass
        root.after(100, poll)

    go.configure(command=start)
    root.after(100, poll)
    root.mainloop()
    return result["ok"]
