"""I/O functions for loading Intan files."""
from pathlib import Path
from typing import Union

from . import _lib
from .core import Recording

def load(
    path: Union[str, Path], allow_truncated: bool = True, verbose: bool = False
) -> Recording:
    """
    Load an Intan RHS file or directory containing RHS files.

    Args:
        path: Path to a single .rhs file or directory containing .rhs files.
              Can be string or Path object.
        allow_truncated: Recover recordings that end partway through a data block.
              Acquisition killed rather than stopped cleanly leaves a trailing
              fragment shorter than one data block; the fragment is unusable but
              every complete block before it is valid. When True (the default) the
              fragment is discarded, a warning naming the dropped byte and sample
              counts is written to stderr, and the rest of the recording is
              returned. When False, such a file raises IOError instead.
        verbose: Print loading progress and a header summary to stdout. Defaults
              to False, so loading is silent. Warnings about discarded or
              irregular data (a truncated final block, timestamp gaps) are
              written to stderr regardless.

    Returns:
        Recording object with loaded data.

    Raises:
        IOError: If the file cannot be read or is not a valid RHS file, or if it
                 ends mid-block and allow_truncated is False.

    Examples:
        >>> # Load single file
        >>> rec = load("data.rhs")
        >>>
        >>> # Load directory
        >>> rec = load("session_data/")
        >>>
        >>> # Refuse to silently drop a partial trailing block
        >>> rec = load("data.rhs", allow_truncated=False)
        >>>
        >>> # Show loading progress
        >>> rec = load("data.rhs", verbose=True)
        >>>
        >>> # Access time vector
        >>> time = rec.data.time  # Computed from timestamps
        >>> data = rec.data.amplifier_data
    """
    # Convert Path to string if needed
    if isinstance(path, Path):
        path = str(path)

    # Load with Rust function
    rust_file = _lib.load(path, allow_truncated, verbose)

    # Wrap in Python class
    return Recording(rust_file)