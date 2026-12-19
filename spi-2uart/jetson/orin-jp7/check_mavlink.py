"""Verify an ArduPilot link. Passive unless --query is explicitly requested."""
import argparse
import time

import serial
from pymavlink.dialects.v20 import ardupilotmega as mav


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", nargs="?", default="/dev/ttySC1")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--query", action="store_true",
                        help="also read SYSID_THISMAV once from a disarmed controller")
    args = parser.parse_args()
    target = None
    with serial.Serial(args.port, args.baud, timeout=0.1, exclusive=True) as port:
        link = mav.MAVLink(port, srcSystem=255, srcComponent=190)
        link.robust_parsing = True
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            for msg in link.parse_buffer(port.read(256)) or []:
                source = msg.get_srcSystem(), msg.get_srcComponent()
                if (target is None and msg.get_type() == "HEARTBEAT"
                        and msg.autopilot == mav.MAV_AUTOPILOT_ARDUPILOTMEGA):
                    target = source
                    print(f"{port.name} at {port.baudrate} baud received an ArduPilot "
                          f"heartbeat from system {source[0]}, component {source[1]}")
                    if not args.query:
                        return
                    if msg.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED:
                        raise SystemExit("Controller armed. Skipped the query.")
                    link.param_request_read_send(*target, b"SYSID_THISMAV", -1)
                elif (source == target and msg.get_type() == "PARAM_VALUE"
                      and msg.param_id == "SYSID_THISMAV"):
                    print(f"Received SYSID_THISMAV = {msg.param_value:g}")
                    return
    raise SystemExit("No reply to the parameter query" if target else "No ArduPilot heartbeat")


if __name__ == "__main__":
    main()
