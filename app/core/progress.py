"""Progress reporting, cancelling and safe file writing for long operations (no Qt)."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")

# Called with (done, total); may raise OperationCancelled to stop the operation.
ProgressCallback = Callable[[int, int], None]
REPORT_EVERY = 500


class OperationCancelled(Exception):
    """The user cancelled a long operation; everything it did has been undone."""


def track(items: Iterable[T], total: int, progress: ProgressCallback | None,
          done: int = 0) -> Iterator[T]:
    """Pass ``items`` through, reporting the progress every few hundred items."""
    if progress is None:
        yield from items
        return
    for count, item in enumerate(items, start=done + 1):
        yield item
        if count % REPORT_EVERY == 0:
            progress(count, total)


@contextlib.contextmanager
def replace_when_done(path: str | Path) -> Iterator[Path]:
    """Yield a temporary path next to ``path`` and move it there if all went well.

    An export that fails or is cancelled leaves no half-written file behind and does not
    damage the file it was going to replace.
    """
    target = Path(path)
    partial = target.with_name(f"{target.name}.{os.getpid()}.part")
    try:
        yield partial
        partial.replace(target)
    except BaseException:
        with contextlib.suppress(OSError):
            partial.unlink(missing_ok=True)
        raise
