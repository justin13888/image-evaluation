"""Printing from several threads."""

import threading

# Use this lock to ensure only one thread writes to the console at a time
print_lock = threading.Lock()


def safe_print(message):
    """Prints a message safely across multiple threads."""
    with print_lock:
        print(message)
