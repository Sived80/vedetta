# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""How big the computer is, for the defaults that cost something (the Engine room records every question Vedetta asks).
Poor = under the minimum Home Assistant recommends for itself, 2 GB of memory or 2 processors. A board sold with 2 GB reports a little less
(the kernel keeps some), so the line is drawn at MIN_MEMORY_BYTES. What cannot be read (not Linux, a closed container) counts as a normal
computer: never an error."""
import os

from . import procfs

MIN_MEMORY_BYTES = 1536 * 1024 ** 2
MIN_PROCESSORS = 2


def memory_bytes() -> int | None:
    """MemTotal of /proc/meminfo in bytes, or None."""
    try:
        for line in procfs.lines("/proc/meminfo", errors="ignore"):
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    except (ValueError, IndexError, OSError):
        return None
    return None


def processors() -> int | None:
    """The processors this process may use, or None."""
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count()


def poor() -> bool:
    """Under the minimum: less memory or fewer processors than Home Assistant recommends."""
    memory, cpus = memory_bytes(), processors()
    return (memory is not None and memory < MIN_MEMORY_BYTES) or (cpus is not None and cpus < MIN_PROCESSORS)
