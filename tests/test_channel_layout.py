"""End-to-end check that multi-channel data lands on the right channel and sample.

Recordings are never committed, so this writes a small synthetic RHS file. Its layout
follows Intan's RHS format spec: within each 128-sample block, all of channel 0's
samples come first, then all of channel 1's, and so on.
"""

import struct
from pathlib import Path

import numpy as np
import pytest

import intan_importer

BLOCK = 128
NUM_BLOCKS = 2
NUM_SAMPLES = BLOCK * NUM_BLOCKS
NUM_AMP, NUM_ADC, NUM_DAC = 4, 3, 2
STIM_STEP_AMPS = 1e-6

# Signal type codes from the RHS header
AMPLIFIER, ADC, DAC = 0, 3, 4


def _qstring(text: str) -> bytes:
    data = text.encode("utf-16-le")
    return struct.pack("<I", len(data)) + data


def _channel(name: str, order: int, signal_type: int) -> bytes:
    return (
        _qstring(name)
        + _qstring(name)
        # native order, custom order, type, enabled, chip channel, reserved, stream
        + struct.pack("<7h", order, order, signal_type, 1, order, 0, 0)
        + struct.pack("<4h", 0, 0, 0, 0)  # spike trigger
        + struct.pack("<2f", 0.0, 0.0)  # impedance
    )


def _header() -> bytes:
    channels = [
        _channel(f"{prefix}-{i}", i, signal_type)
        for prefix, signal_type, count in (
            ("A", AMPLIFIER, NUM_AMP),
            ("ADC", ADC, NUM_ADC),
            ("DAC", DAC, NUM_DAC),
        )
        for i in range(count)
    ]
    return b"".join(
        [
            struct.pack("<I2hf", 0xD69127AC, 3, 3, 30000.0),
            struct.pack("<h8f", 0, *[0.0] * 8),  # DSP and bandwidth
            struct.pack("<h2f", 0, 0.0, 0.0),  # notch off, impedance test
            struct.pack("<2h3f", 0, 0, STIM_STEP_AMPS, 0.0, 0.0),
            _qstring("") * 3,  # notes
            struct.pack("<2h", 1, 14),  # DC amplifier data saved, board mode
            _qstring(""),  # reference channel
            struct.pack("<h", 1),  # one signal group
            _qstring("Port A") + _qstring("A"),
            struct.pack("<3h", 1, len(channels), NUM_AMP),
            *channels,
        ]
    )


def _raw_words() -> dict[str, np.ndarray]:
    """Raw uint16 words, shape (channels, samples), distinct for every channel."""

    def ramp(num_channels: int, base: int, step: int) -> np.ndarray:
        channel, sample = np.ogrid[:num_channels, :NUM_SAMPLES]
        return (base + channel * step + sample).astype("<u2")

    # A different pulse on each channel; bit 8 makes odd channels negative
    stim = np.zeros((NUM_AMP, NUM_SAMPLES), dtype="<u2")
    for ch in range(NUM_AMP):
        start = 20 + 50 * ch
        stim[ch, start : start + 10] = (ch % 2) << 8 | (10 + ch)

    return {
        "amplifier": ramp(NUM_AMP, 32768, 1000),
        "dc": ramp(NUM_AMP, 0, 256),
        "stim": stim,
        "adc": ramp(NUM_ADC, 30000, 2000),
        "dac": ramp(NUM_DAC, 20000, 3000),
    }


@pytest.fixture
def layout_file(tmp_path: Path) -> Path:
    raw = _raw_words()
    blocks = []
    for start in range(0, NUM_SAMPLES, BLOCK):
        window = slice(start, start + BLOCK)
        blocks.append(np.arange(start, start + BLOCK, dtype="<i4").tobytes())
        # C order writes each channel's 128 samples contiguously
        blocks += [words[:, window].tobytes() for words in raw.values()]

    path = tmp_path / "layout.rhs"
    path.write_bytes(_header() + b"".join(blocks))
    return path


def _expected(attribute: str) -> np.ndarray:
    raw = {name: words.astype(np.float64) for name, words in _raw_words().items()}
    if attribute == "stim_data":
        words = _raw_words()["stim"].astype(int)
        return (words & 0xFF) * np.where(words & 0x100, -1.0, 1.0)
    return {
        "amplifier_data": (raw["amplifier"] - 32768) * 0.195,
        "dc_amplifier_data": (raw["dc"] - 512) * 0.01923,
        "board_adc_data": (raw["adc"] - 32768) * 312.5e-6,
        "board_dac_data": (raw["dac"] - 32768) * 312.5e-6,
    }[attribute]


@pytest.mark.parametrize(
    "attribute",
    [
        "amplifier_data",
        "dc_amplifier_data",
        "stim_data",
        "board_adc_data",
        "board_dac_data",
    ],
)
def test_load_multichannel_keeps_channels_separate(layout_file, attribute):
    data = getattr(intan_importer.load(layout_file).data, attribute)
    np.testing.assert_allclose(data, _expected(attribute), rtol=1e-6, atol=1e-9)
