# tests/test_basic.py
"""Basic functionality tests for intan_importer."""
import inspect
import os

import numpy as np
import pytest
import intan_importer
from importlib.metadata import version
from pathlib import Path

def test_import():
    """Test that the module can be imported."""
    assert hasattr(intan_importer, 'load')
    assert hasattr(intan_importer, '__version__')
    assert hasattr(intan_importer, 'Recording')

def test_version_matches_installed_package_metadata():
    """Version is a valid string and agrees with what was actually installed.

    Comparing against importlib.metadata rather than a literal keeps this from
    failing on every release bump while still catching a stale __init__.py.
    """
    assert isinstance(intan_importer.__version__, str)
    assert intan_importer.__version__ == version("intan-importer")

# Since we don't have test data files in the repo, we can only test the structure
def test_recording_class_exists():
    """Test that Recording class is available."""
    assert intan_importer.Recording is not None

def test_load_allow_truncated_defaults_to_true():
    """Recovering a partial trailing block is the default behavior."""
    sig = inspect.signature(intan_importer.load)
    assert sig.parameters["allow_truncated"].default is True

def test_load_allow_truncated_reaches_the_extension():
    """The kwarg is accepted by the Rust binding, not just the Python wrapper.

    A missing path fails inside the loader, so reaching OSError proves the
    argument was passed through rather than rejected as an unexpected keyword.
    """
    for allow in (True, False):
        with pytest.raises(OSError):
            intan_importer.load("does_not_exist.rhs", allow_truncated=allow)

def test_load_verbose_defaults_to_false():
    """Loading is silent on stdout unless the caller asks for progress."""
    sig = inspect.signature(intan_importer.load)
    assert sig.parameters["verbose"].default is False


def test_load_verbose_reaches_the_extension():
    """verbose is accepted by the Rust binding, not just the Python wrapper."""
    for verbose in (True, False):
        with pytest.raises(OSError):
            intan_importer.load("does_not_exist.rhs", verbose=verbose)


def test_load_missing_file_quiet_by_default_prints_nothing(capfd):
    """No progress output reaches stdout from the Rust side by default.

    capfd captures at the file-descriptor level, so Rust println! is caught.
    """
    with pytest.raises(OSError):
        intan_importer.load("does_not_exist.rhs")
    assert capfd.readouterr().out == ""


# Point INTAN_TEST_RHS at a real recording to run the file-based tests locally.
SAMPLE_RHS = Path(os.environ.get("INTAN_TEST_RHS", "test_data/sample.rhs"))
requires_sample = pytest.mark.skipif(
    not SAMPLE_RHS.exists(), reason="Test data not available"
)


@requires_sample
def test_stim_data_present_is_float64():
    """stim_data is float64 microamps, not the old truncated int32."""
    rec = intan_importer.load(SAMPLE_RHS)
    if rec.data is None or rec.data.stim_data is None:
        pytest.skip("Sample file has no stim data")
    assert rec.data.stim_data.dtype == np.float64


@requires_sample
def test_load_sample_quiet_by_default(capfd):
    """Loading a real file prints nothing to stdout unless verbose=True."""
    intan_importer.load(SAMPLE_RHS)
    assert capfd.readouterr().out == ""


@requires_sample
def test_load_sample_verbose_prints_progress(capfd):
    """verbose=True restores the progress output."""
    intan_importer.load(SAMPLE_RHS, verbose=True)
    assert capfd.readouterr().out != ""


# If you want to test with actual files during development, you can mark tests
# to skip them in CI or when files aren't available
@pytest.mark.skipif(
    not Path("test_data/sample.rhs").exists(),
    reason="Test data not available"
)
def test_load_single_file():
    """Test loading a single RHS file."""
    rec = intan_importer.load("test_data/sample.rhs")
    assert rec.data_present
    assert rec.duration > 0
    assert rec.num_samples > 0