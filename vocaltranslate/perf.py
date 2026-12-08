import os


def cpu_threads():
    count = os.cpu_count() or 4
    return max(2, min(8, count // 2 if count > 4 else count))
