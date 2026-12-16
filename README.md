

Fast Python bindings for reading Intan RHS files, powered by Rust for high performance.

> **Warning**: Versions before 0.4.1 scrambled multi-channel data. If you loaded recordings with an earlier version, reload them and redo any analysis that used them. See [Upgrading to 0.4.1](#upgrading-to-041).

## Quick Start

```python
import intan_importer

# Load a single RHS file or a directory of files
rec = intan_importer.load("data.rhs")

# Access the data
time = rec.data.time               # Time vector in seconds
data = rec.data.amplifier_data     # Neural data in microvolts
```

## Data Structure

```
Recording object (rec)
│
├── .duration                → total duration in seconds
├── .num_samples             → total number of samples
├── .sample_rate             → sampling rate in Hz
├── .num_channels            → number of amplifier channels
├── .data_present            → bool, whether data exists
├── .source_files            → list of source files (if multiple)
│
├── .header
│   ├── .sample_rate         → sampling rate in Hz
│   ├── .notch_filter_frequency → 50, 60, or None
│   ├── .reference_channel   → reference channel name
│   ├── .note1, .note2, .note3 → user notes
│   ├── .amplifier_channels  → list of channel info
│   └── .board_adc_channels  → list of ADC channel info
│
├── .data (if present)
│   ├── .time                → time vector in seconds (float64)
│   ├── .timestamps          → sample numbers (int32)
│   ├── .amplifier_data      → neural data (µV, float64)
│   ├── .board_adc_data      → auxiliary inputs (V, float64)
│   ├── .board_dig_in_data   → digital inputs (0 or 1)
│   ├── .stim_data           → stimulation current (µA, float64, signed)
│   └── ... (other optional data types)
│
└── Methods:
    ├── .get_channel_data(channel, start_time, end_time)
    ├── .get_time_slice(start_time, end_time) 
    └── .summary()
```

## Key Features

### Time Vectors
Both time representations are available in the data object:
```python
time = rec.data.time          # Time in seconds (computed from timestamps)
timestamps = rec.data.timestamps  # Raw sample numbers

# Convert between them
time_manual = timestamps / rec.sample_rate  # Same as rec.data.time
```

### Channel Access
Access channels by index or name:
```python
# By index
data = rec.get_channel_data(0)

# By channel name
data = rec.get_channel_data("CA1")

# With time window (in seconds)
data = rec.get_channel_data("CA1", start_time=10.0, end_time=20.0)
```

### Channel Information
```python
for i, ch in enumerate(rec.header.amplifier_channels):
    print(f"Channel {i}: {ch.custom_channel_name} ({ch.electrode_impedance_magnitude:.0f} Ω)")
```

### Incomplete Recordings
Acquisition that is killed rather than stopped cleanly leaves a file ending partway
through a data block. The trailing fragment is unusable, but every complete block
before it is valid, so by default it is discarded and the rest of the recording is
returned, with a warning on stderr naming the dropped bytes and samples:

```
Warning: session.rhs ends mid-block. Discarding a trailing partial block of 6144 bytes
(~87 of 128 samples, ~0.003 seconds); keeping 2808 complete blocks.
```

Pass `allow_truncated=False` to reject these files with an `OSError` instead:

```python
rec = intan_importer.load("session.rhs", allow_truncated=False)
```

### Progress Output
Loading is silent by default. Pass `verbose=True` to print progress and a header
summary to stdout:

```python
rec = intan_importer.load("session.rhs", verbose=True)
```

Warnings (a discarded partial block, timestamp gaps) go to stderr either way.


## Data Types

- **Time**: Seconds (float64)
- **Timestamps**: Sample numbers (int32)
- **Amplifier data**: Microvolts (µV, float64)
- **ADC data**: Volts (V, float64)
- **Digital data**: Binary (0 or 1)
- **Stimulation data**: Microamps (µA, float64), signed by stimulation polarity



## Upgrading to 0.4.1

**Reload all multi-channel data.** Earlier versions mixed up channels and sample times
within each 128-sample block, so each output channel was a blend of several real ones.

- **Affected:** amplifier, DC amplifier, stim, ADC and DAC data, whenever the recording
  has more than one channel of that type.
- **Not affected:** timestamps, digital inputs and outputs, and any type with only one
  channel.

There are also two breaking changes:

- **`stim_data` is now float64 microamps.** It used to be int32, and the values
  were wrong: the current was truncated to an integer, so normal stim step sizes
  came out as 0. Any stim data loaded with an earlier version should be reloaded.
- **Loading no longer prints progress by default.** Earlier versions printed
  progress and a header summary to stdout on every `load()`. Pass `verbose=True`
  to get it back. Warnings still go to stderr.
