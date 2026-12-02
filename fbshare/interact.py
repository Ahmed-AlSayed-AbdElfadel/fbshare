"""Console question with a time limit, used by the interactive recovery pause (the program never waits forever)."""
import queue
import threading


def ask_with_timeout(prompt, timeout_s):
    """Returns the typed line, 'q' when there is no console (EOF), or None when nobody answered in time."""
    q = queue.Queue()

    def worker():
        try:
            q.put(input(prompt))
        except EOFError:
            q.put("q")
    threading.Thread(target=worker, daemon=True).start()
    try:
        return q.get(timeout=timeout_s)
    except queue.Empty:
        return None
