# 2P-PLE Automated Sweep

Automated Two-Photon Photoluminescence Excitation (2P-PLE) sweep for an ultrafast laser spectroscopy setup. The script steps a tunable Ti:Sapphire laser through a user-defined wavelength range, moves a power meter into the beam with a motorized flipper, converges the optical power to a target value using a motorized polarizer attenuator, moves the meter back out, acquires a spectrum with a CCD detector, and logs all experimental parameters to a CSV file.

A second script, `power_convergence_mff101.py`, sets the power to one target after another without running a sweep.

---

## Hardware

| Device | Role | Interface |
|---|---|---|
| Coherent Chameleon Ultra II | Tunable Ti:Sapphire excitation laser | Serial (COM6, 19200 baud) |
| Thorlabs PM100D | Optical power meter | USB-TMC (PyVISA, no NI-VISA required) |
| Thorlabs K10CR2 + GL10-C polarizer (**GLP**) | Glan-Laser Calcite Polarizer — variable power attenuator | USB (Thorlabs Kinesis) |
| Thorlabs K10CR2 + half-wave plate (**HWP**) | Half-wave plate — maintains polarization state | USB (Thorlabs Kinesis) |
| Thorlabs K10CR2 + output polarizer (**POL**) | Output polarizer — selects p-pol or s-pol | USB (Thorlabs Kinesis) |
| Thorlabs SC30 + SHBH1(T) shutter (**beam shutter**) | Mechanical beam shutter — gates light to sample | Serial (COM7, 115200 baud) |
| Thorlabs MFF101 flipper (SN 37011769) | Holds the PM100D — moves the power meter in and out of the beam | USB (Thorlabs Kinesis) |
| Princeton Instruments CCD + LightField | Spectrum acquisition | LightField .NET Automation API |

### Power attenuation scheme

The GLP and HWP rotation mounts work together as a continuously variable attenuator. The GLP (Glan-Laser Calcite Polarizer) transmits the component of light aligned with its optical axis; rotating it changes the fraction of the beam that passes through (following Malus's law). The HWP ensures the polarization state remains correct after the GLP: whenever the GLP moves by Δ°, the HWP is automatically moved by Δ/2°. This coupling is implemented in `k10cr2.py` and used throughout `power_convergence.py`, `power_convergence_mff101.py`, and `sweep-ple.py`.

### Power meter flipper

The PM100D is mounted on the MFF101 flipper:

| MFF101 position | Orientation | Beam path |
|---|---|---|
| Position 1 | Horizontal | Power meter out of the beam — light can reach the sample |
| Position 2 | Vertical | Power meter in the beam — power can be measured |

In a sweep, the flipper is in Position 2 for the wavelength change, power convergence, and the logged power reading, and in Position 1 for spectrum acquisition. Power is therefore measured just before each spectrum, not during it.

### Beam shutter

The SC30 (Thorlabs) drives a high-speed mechanical shutter (SHBH1(T)) on channel 1. It is kept **closed** during laser wavelength changes and power convergence, and is opened only during LightField spectrum acquisition. This prevents the sample from being exposed to unconverged or unstabilized power.

---

## File Structure

```
2p-ple-auto/
├── sweep-ple.py                 # Main experiment script — run this
├── power_convergence_mff101.py  # Interactive power setting (no sweep, no LightField)
├── power_convergence.py         # Bisection-based power convergence algorithm
├── pm100d.py                    # Thorlabs PM100D power meter driver
├── k10cr2.py                    # Thorlabs K10CR2 rotation mount driver
├── mff101.py                    # Thorlabs MFF101 flipper driver
├── sc30.py                      # Thorlabs SC30 beam shutter driver
├── environment.yml              # Conda environment export
└── Other codes/                 # Earlier single-purpose scripts kept for reference
```

`sweep-ple.py` needs `power_convergence.py`, `pm100d.py`, `k10cr2.py`, `mff101.py`, and `sc30.py` in the same directory. `power_convergence_mff101.py` needs the same files except `sc30.py`. Both scripts add their own folder to the Python path, so they can be launched from any working directory, including from Spyder.

---

## Module Descriptions

### `pm100d.py`
Driver for the Thorlabs PM100D optical power meter over USB using PyVISA (pyvisa-py backend; NI-VISA is not required). On connection it sets auto-range, configures the calibration wavelength, sets units to Watts, and applies 500-point averaging. Exposes `open_meter()`, `close_meter()`, `set_wavelength()`, `get_power()`, and `read_power_array()`. `open_meter()` sets the calibration wavelength to 500 nm unless told otherwise; `sweep-ple.py` then updates it at each sweep step so the meter uses the correct photodiode responsivity curve.

### `k10cr2.py`
Driver for the Thorlabs K10CR2 stepper motor rotation mount using the pylablib Kinesis backend. Handles device discovery, connection, homing, angle read-back, and absolute positioning. The K10CR2 is not in pylablib's built-in unit table, so angle conversion uses the directly derived constant `COUNTS_PER_DEG = 409600 / 3` (≈ 136533 counts per degree). The module also implements `set_glp_angle()`, which moves the GLP to a new angle and automatically shifts the HWP by half the delta in a single coupled call.

### `power_convergence.py`
Implements bisection search to converge the optical power (measured by the PM100D) to a user-specified target by adjusting the GLP angle. The algorithm first probes both ends of the search range to bracket the target power, then repeatedly bisects the angle interval, measuring power at each midpoint, until the reading is within the specified tolerance. Bisection is used rather than a fixed-step walk because Malus's law guarantees the power-vs-angle curve is monotone over any 90° window, making bisection both faster (it halves the search range on every iteration) and more robust. If the target lies outside the power range found at the two ends, it raises an error. Default tolerance is 0.1 mW; default settle time after each move is 2 s; default GLP search range is 75°–100°.

The file can also be run directly for a single convergence. In that case it prompts for the laser wavelength, target, tolerance, and GLP range (prompt defaults 0°–90°). It does not control the MFF101, so the power meter must already be in the beam.

### `power_convergence_mff101.py`
Interactive script that sets the power to one target after another, using the PM100D on the MFF101 flipper and `converge_power()` from `power_convergence.py`. See [Setting Power Without a Sweep](#setting-power-without-a-sweep).

### `mff101.py`
Driver for the Thorlabs MFF101 flipper using the pylablib Kinesis backend. Exposes `open_flipper()`, `close_flipper()`, `get_position()`, and `move_to_position()`, which waits until the flipper reports arrival and raises `TimeoutError` after 2 s. Can be run directly to check the flipper by itself.

### `sc30.py`
Driver for the Thorlabs SC30 optical beam shutter controller over a USB virtual COM port (COM7). Communicates using the SC30's serial command set: `swtrig1=1` opens the shutter and `swtrig1=0` closes it. The SC30 echoes every command before the response; the driver strips the echo and prompt characters to parse the value. Exposes `open_controller()`, `close_controller()`, `open_shutter()`, `close_shutter()`, and `get_status()`.

### `sweep-ple.py`
Main experiment script. Integrates the driver modules and `converge_power()` with the Coherent Chameleon Ultra II laser (serial) and Princeton Instruments LightField (headless .NET Automation API) to run a full 2P-PLE sweep. See the step-by-step description below.

---

## Software Requirements

- **Python** — Anaconda environment `lab-controls`
- **pyserial** ≥ 3.5
- **pyvisa** + **pyvisa-py** + **pyusb** (NI-VISA runtime is *not* required)
- **pylablib** ≥ 1.4.4
- **pythonnet** (`clr`) — for the LightField .NET API
- **Princeton Instruments LightField** installed at the default path:
  `C:\Program Files\Princeton Instruments\LightField`

```bash
conda activate lab-controls
pip install pyserial pyvisa pyvisa-py pyusb pylablib pythonnet
```

pylablib 1.4.4 imports `pkg_resources`, which setuptools has deprecated. `sweep-ple.py` hides that warning; other scripts may still print it. It is harmless with the setuptools version in `environment.yml` (80.10.2).

---

## How to Run

From the Anaconda `lab-controls` environment:

```bash
C:\Users\schul\anaconda3\envs\lab-controls\python.exe sweep-ple.py
```

Or open **Spyder** from Anaconda Navigator (it picks up `lab-controls` automatically) and run `sweep-ple.py` from there.

Close Thorlabs Kinesis/APT first; it can prevent the script from connecting to the flipper and rotation mounts.

---

## What `sweep-ple.py` Does — Step by Step

### 1. Pre-run checklist

The script opens with a printed checklist and waits for the user to press Enter before touching any hardware:

- 900 nm short-pass dichroic beamsplitter is in position
- 650 nm short-pass filter is in the collection path
- CCD sensor temperature has reached −70 °C in LightField
- Spectrometer slit is centered on the back focal plane (BFP) image
- Laser wavelength is close to the tuning range
- Slit is engaged
- Blazed grating is engaged

It then asks for a **name for the output folder** (see [Output](#output)).

### 2. Hardware initialization

1. **PM100D pre-check** — opens and reads the power meter to confirm it is connected and responding. Exits with an error message if it is not.
2. **MFF101 flipper** — connected and moved to Position 1 (power meter out of the beam). Exits with an error message if it does not respond.
3. **SC30 beam shutter** — connected and immediately closed. It only opens during spectrum acquisition.
4. **LightField** — started in background mode (no GUI window) using the .NET Automation API.
5. **Output folder** — created in the script directory. All spectra and the log CSV are saved here.
6. **CCD sensor temperature** — read from LightField. If the sensor has not locked at −70 °C (within ±2 °C), a warning is printed and the user is asked whether to continue.
7. **LightField experiment** — the user selects a saved experiment from a numbered list. After loading, the grating moves into position (10 s wait, done once). The save directory and base filename are applied to LightField *after* loading, because loading an experiment resets all file settings to what was saved inside it.
8. **Integration time** — the user enters the CCD exposure time in seconds. This value is set in LightField and kept for all wavelengths.
9. **PM100D** — reopened for the sweep.
10. **K10CR2 rotation mounts** — all connected Kinesis devices are listed. The user assigns each K10CR2 one of three names: **GLP**, **HWP**, or **POL**. The three stages are then homed one by one; a stage that already reports itself as homed is not homed again.
11. **Output polarization** — the user selects p-pol or s-pol. The POL stage moves to 133° for p-pol or 43° for s-pol and stays there for the entire sweep.
12. **Starting angles** — current GLP and HWP angles are shown. The user can optionally override them before the sweep begins.

### 3. Sweep parameters

The user enters:

| Parameter | Default |
|---|---|
| Start wavelength (nm) | 1064 |
| Stop wavelength (nm, inclusive) | 1056 |
| Step size (nm, negative = sweep down) | −4 |
| Target power (mW) | — |
| Power tolerance (mW) | 0.1 |
| GLP angle_min (°) | 75.0 |
| GLP angle_max (°) | 100.0 |
| Enable alignment mode? | No |
| Wavelengths between alignment checks (asked only if enabled) | 2 |

### 4. Sweep loop (repeated for each wavelength)

**a. Optional alignment check**

If alignment mode is enabled and the configured interval has elapsed (not before the first wavelength), the script pauses for a focus check:

1. Alignment mode is turned on (`ALIGN=1`) — the Chameleon reduces its output power to a safe level — and the script waits 5 s.
2. The SC30 mechanical beam shutter is closed.
3. The laser shutter is opened (`S=1`) so the reduced-power beam exits the laser head.
4. The console prints: *"Put on ND filter on the laser path before checking focus. Take out ND filter before clicking enter."* The script waits for the user to press Enter.
5. After Enter: the SC30 mechanical beam shutter is closed again (ensuring no exposure during the transition), alignment mode is turned off (`ALIGN=0`), and the script waits 5 s before continuing.

**b. Power meter into the beam**

The MFF101 moves to Position 2.

**c. Wavelength change**

The laser is commanded to the target wavelength (`VW= <nm>`). The script polls the laser every second for up to 20 s until the reported wavelength is within ±0.5 nm of the target. If the laser is still more than 1 nm away after 5 s, the set command is resent once (guards against the first serial command after port open being silently dropped by the Chameleon). If the target is not reached within 20 s, a warning is printed and the sweep continues.

**d. Power convergence**

1. The PM100D calibration wavelength is updated to the current excitation wavelength.
2. The laser stabilizes for 5 s.
3. The laser shutter is opened (`S=1`).
4. Power is read after a 4 s stabilization wait.
5. If the reading is outside the tolerance, `converge_power()` is called:
   - The GLP is moved to `angle_min`, then to `angle_max`, to bracket the target power.
   - Bisection then narrows the GLP angle until the measured power is within tolerance. The HWP tracks at half the GLP delta on every move.
   - If convergence fails (e.g. the target is out of range), a warning is printed and the sweep **continues at the current power**, so check `power_mw` in the log.
6. The final GLP and HWP angles are recorded.
7. After a further 4 s wait, the power is read again. This reading is the one written to the log.

**e. Spectrum acquisition**

1. The MFF101 moves to Position 1 (power meter out of the beam), followed by a 0.5 s wait.
2. The SC30 mechanical beam shutter is opened.
3. LightField acquires one frame with the base filename `PLE<wavelength>` (e.g., `PLE1064`), saved to the output folder.
4. The script waits for LightField to signal completion.
5. The SC30 mechanical beam shutter is closed.
6. The laser shutter is closed (`S=0`).

### 5. Shutdown

After the last wavelength, or if the sweep stops early:

1. **Failsafe cleanup** — SC30 closed, SC30 controller disconnected, laser shutter closed, alignment mode turned off.
2. **Stage reset** — the user is asked whether to return GLP → 75.0° and HWP → 66.0°.
3. **All connections closed** — K10CR2 stages, MFF101, PM100D, LightField (`auto.Dispose()`).
4. **Laser standby** — the user is asked whether to return the laser to 700 nm and activate standby mode (`L=0`). If yes: the wavelength is set to 700 nm, the script waits 10 s for the laser to stabilize, then sends the standby command.
5. **Log saved** — the sweep table is printed to the console and saved as `sweep_ple_<timestamp>.csv` in the output folder.

**If the sweep stops early:**

- After Ctrl+C during the sweep, the wavelengths logged so far are still saved. After a hardware or serial error they are **not** written to the CSV; the spectra already acquired remain in the output folder.
- The cleanup does not move the flipper, so the power meter may be left in the beam (Position 2). The next run moves it to Position 1 at startup.

---

## Output

Each run of `sweep-ple.py` produces a folder `<name>_<YYYYMMDD>_<HHMMSS>/`, where `<name>` is entered at the start (e.g. `test1_20261216_151446`). If the name is left blank, the folder is just `<YYYYMMDD>_<HHMMSS>/`. It contains:

- **`PLE<wavelength> ….spe`** — LightField spectrum file for each wavelength point. LightField appends its own suffix, e.g. `PLE1020 15_16_54 2809.spe`
- **`sweep_ple_<timestamp>.csv`** — log table with columns:

| Column | Description |
|---|---|
| `wavelength_nm` | Excitation wavelength (nm) |
| `power_mw` | Optical power measured just before acquisition (mW) |
| `integration_time_s` | CCD integration time (s) |
| `glp_deg` | Final GLP angle (°) |
| `hwp_deg` | Final HWP angle (°) |
| `lf_file` | Path to the saved LightField spectrum file |

---

## Setting Power Without a Sweep

`power_convergence_mff101.py` sets the power to a series of targets, for example for a power-dependence measurement. It does not control the laser, the SC30 shutter, or LightField.

**Before starting:** set the laser wavelength, open the laser shutter, and set the calibration wavelength on the PM100D itself. The script reads that wavelength but does not change it.

```bash
C:\Users\schul\anaconda3\envs\lab-controls\python.exe power_convergence_mff101.py
```

1. The MFF101 moves to Position 1, and the PM100D wavelength and current reading are shown (the meter is out of the beam at this point).
2. The user names the **GLP** and **HWP** mounts and presses Enter to skip any others. Both are homed once per run.
3. The user enters starting angles (Enter = GLP 75°, HWP 66°).
4. For each target, the user enters the power (mW), tolerance (Enter = 0.1 mW), and GLP search range (Enter = 75°–90°). The meter moves into the beam, the power converges, the result is logged, and the meter moves out.
5. Entering `q` at the power prompt returns GLP to 75° and HWP to 66°, disconnects everything, and exits.

If a target cannot be reached, nothing is logged and GLP/HWP return to their previous angles. After Ctrl+C or a hardware error during convergence, the meter is left in the beam because the power is not known at that moment.

Results are saved after every target to `power_log_<YYYYMMDD>_<HHMMSS>.csv` in the script directory: the PM100D wavelength in the first row, then the columns `power_mw`, `glp_deg`, and `hwp_deg`.

---

## Key Parameters

| Parameter | File | Default | Description |
|---|---|---|---|
| `PORT` | `sweep-ple.py` | `COM6` | Laser serial port |
| `BAUD` | `sweep-ple.py` | `19200` | Serial baud rate |
| `TARGET_TEMP_C` | `sweep-ple.py` | `−70.0` | Expected CCD temperature (°C) |
| `COM_PORT` | `sc30.py` | `COM7` | SC30 beam shutter serial port |
| `MFF_SERIAL` | `mff101.py` | `37011769` | MFF101 flipper serial number |
| `MOVE_TIMEOUT_S` | `mff101.py` | `2.0` | Maximum time allowed for a flipper move (s) |
| `TOLERANCE_MW` | `power_convergence.py` | `0.1` | Power convergence tolerance (mW) |
| `SETTLE_S` | `power_convergence.py` | `2.0` | Settle time after each GLP move (s) |
| `VISA_ADDRESS` | `pm100d.py` | `USB0::0x1313::0x8078::P0007396::INSTR` | PM100D VISA address |
| `GLP_DEFAULT_DEG`, `HWP_DEFAULT_DEG` | `power_convergence_mff101.py` | `75.0`, `66.0` | Default starting and exit angles (°) |
| `GLP_MIN_DEFAULT_DEG`, `GLP_MAX_DEFAULT_DEG` | `power_convergence_mff101.py` | `75.0`, `90.0` | Default GLP search range (°) |
