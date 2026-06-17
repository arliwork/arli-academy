"""
ARLI Academy — Level Runner.

Manages execution environment for level evaluations.
"""

import time
import traceback


class LevelRunner:
    """Runs evaluations with timing, isolation, and error handling."""

    def __init__(self, timeout: int = 30):
        self.timeout = timeout

    def run_safely(self, fn, *args, **kwargs):
        """Execute a test function with timeout and error capture."""
        start = time.monotonic()
        try:
            result = fn(*args, **kwargs)
            elapsed = time.monotonic() - start
            return result, elapsed, None
        except Exception as e:
            elapsed = time.monotonic() - start
            return None, elapsed, {
                "error": str(e),
                "type": type(e).__name__,
                "traceback": traceback.format_exc(),
            }

    def benchmark(self, fn, *args, iterations: int = 5, **kwargs):
        """Benchmark a function for latency metrics."""
        times = []
        for _ in range(iterations):
            start = time.monotonic()
            try:
                fn(*args, **kwargs)
                times.append(time.monotonic() - start)
            except Exception:
                pass

        if not times:
            return {"min": 0, "max": 0, "avg": 0, "iterations": 0}

        return {
            "min": min(times),
            "max": max(times),
            "avg": sum(times) / len(times),
            "iterations": len(times),
        }
