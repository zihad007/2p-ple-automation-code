# -*- coding: utf-8 -*-
"""
mff101.py
Control module for the Thorlabs MFF101 motorized filter flipper.
Uses pylablib (Kinesis backend) to communicate via USB.

pylablib reports the flipper state as 0 or 1:
  state 0 -> Position 1
  state 1 -> Position 2

Usage (standalone):
    python mff101.py

    Reads and displays the current position.
      - If in Position 1: asks for confirmation, then moves to Position 2.
      - If in Position 2: moves to Position 1, then asks for confirmation
        and moves to Position 2.
"""

import time

from pylablib.devices import Thorlabs

MFF_SERIAL = "37011769"
MOVE_TIMEOUT_S = 2.0  # flipper transit time is set to .5s


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def open_flipper(serial=MFF_SERIAL):
    """Connect to the MFF101 by serial number and return the device."""
    return Thorlabs.MFF(serial)


def close_flipper(flipper):
    flipper.close()


def get_position(flipper):
    """Return 1 or 2, or None if the flipper is currently moving."""
    state = flipper.get_state()
    return None if state is None else state + 1


def move_to_position(flipper, position, timeout_s=MOVE_TIMEOUT_S):
    """Move to position 1 or 2 and block until the flipper reports arrival."""
    flipper.move_to_state(position - 1)
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if get_position(flipper) == position:
            return
        time.sleep(0.1)
    raise TimeoutError(f"MFF101 did not reach position {position} within {timeout_s} s")


def prompt_yes(message):
    """Ask the user to press Enter to continue; 'n' aborts. Returns True to proceed."""
    return input(f"{message} [Enter = yes, n = no]: ").strip().lower() not in ("n", "no")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    flipper = Thorlabs.MFF(MFF_SERIAL)
    try:
        position = get_position(flipper)
        # A None reading means it is mid-transit; wait briefly and re-read.
        if position is None:
            time.sleep(MOVE_TIMEOUT_S / 2)
            position = get_position(flipper)
        print(f"MFF101 ({MFF_SERIAL}) is currently in Position {position}")

        if position == 2:
            print("Moving to Position 1...")
            move_to_position(flipper, 1)
            print("Now in Position 1")

        if prompt_yes("Move the flipper to Position 2?"):
            move_to_position(flipper, 2)
            print(f"Now in Position {get_position(flipper)}")
        else:
            print("Left in Position", get_position(flipper))
    finally:
        flipper.close()
