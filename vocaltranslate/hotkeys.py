import threading


def key_name(key):
    char = getattr(key, "char", None)
    if char:
        return char.lower()
    name = getattr(key, "name", None)
    if name:
        return name.lower()
    return str(key).lower()


def available():
    try:
        import pynput.keyboard

        return True
    except Exception:
        return False


class Hotkeys:
    def __init__(self, bindings, on_down, on_up):
        self.bindings = {name.lower(): action for action, name in bindings.items() if name}
        self.on_down = on_down
        self.on_up = on_up
        self.listener = None
        self.held = set()

    def start(self):
        from pynput import keyboard

        self.listener = keyboard.Listener(on_press=self.press, on_release=self.release)
        self.listener.daemon = True
        self.listener.start()

    def press(self, key):
        name = key_name(key)
        action = self.bindings.get(name)
        if action and name not in self.held:
            self.held.add(name)
            self.on_down(action)

    def release(self, key):
        name = key_name(key)
        action = self.bindings.get(name)
        if action:
            self.held.discard(name)
            self.on_up(action)

    def stop(self):
        if self.listener is not None:
            try:
                self.listener.stop()
            except Exception:
                pass
            self.listener = None


def capture_next(callback):
    from pynput import keyboard

    done = threading.Event()

    def press(key):
        if done.is_set():
            return False
        done.set()
        callback(key_name(key))
        return False

    listener = keyboard.Listener(on_press=press)
    listener.daemon = True
    listener.start()
    return listener
