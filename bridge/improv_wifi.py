"""Give the actionLED bridge its Wi-Fi network over USB (Improv serial protocol).

    python bridge/improv_wifi.py COM3

Lists the networks the bridge can see, asks for the network name and password
(the password is not echoed), sends them, and prints the address the bridge got.
Nothing is written to disk. Needs pyserial (it comes with ESPHome).
"""

from __future__ import annotations

import getpass
import re
import sys
import time

import serial

HEADER = b"IMPROV"
VERSION = 1
TYPE_STATE, TYPE_ERROR, TYPE_RPC, TYPE_RESULT = 1, 2, 3, 4
CMD_WIFI, CMD_STATE, CMD_INFO, CMD_SCAN = 1, 2, 3, 4
STATES = {2: "ready", 3: "connecting", 4: "connected"}
ERRORS = {1: "invalid packet", 2: "unknown command", 3: "could not connect (wrong name or password?)",
          0xFF: "unknown error"}


def packet(kind: int, data: bytes) -> bytes:
    body = HEADER + bytes([VERSION, kind, len(data)]) + data
    return body + bytes([sum(body) & 0xFF]) + b"\n"


def rpc(command: int, data: bytes = b"") -> bytes:
    return packet(TYPE_RPC, bytes([command, len(data)]) + data)


def result_strings(payload: bytes) -> list[str]:
    """Strings of an RPC result: command, length, strings (a checksum byte may follow)."""
    data = payload[2 : 2 + payload[1]] if len(payload) >= 2 else b""
    out, i = [], 0
    while i < len(data):
        size = data[i]
        out.append(data[i + 1 : i + 1 + size].decode("utf-8", "replace"))
        i += 1 + size
    return out


class Bridge:
    def __init__(self, port: str) -> None:
        self.port = serial.Serial()
        self.port.port, self.port.baudrate, self.port.timeout = port, 115200, 0.1
        self.port.dtr = self.port.rts = False  # do not reset the ESP32 on open
        self.port.open()
        self.buffer = b""

    def send(self, data: bytes) -> None:
        self.port.write(data)

    def read(self, seconds: float):
        """Yield ("packet", kind, data) and ("line", text) for `seconds`."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.buffer += self.port.read(256)
            while True:
                start = self.buffer.find(HEADER)
                if start < 0:
                    *lines, self.buffer = self.buffer.split(b"\n")
                    for line in lines:
                        yield ("line", line.decode("utf-8", "replace").strip())
                    break
                for line in self.buffer[:start].split(b"\n")[:-1]:
                    yield ("line", line.decode("utf-8", "replace").strip())
                self.buffer = self.buffer[start:]
                if len(self.buffer) < 9 or len(self.buffer) < 10 + self.buffer[8]:
                    break
                size = self.buffer[8]
                body, check = self.buffer[: 9 + size], self.buffer[9 + size]
                self.buffer = self.buffer[10 + size :]
                if sum(body) & 0xFF == check:
                    yield ("packet", body[7], body[9:])


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    bridge = Bridge(sys.argv[1])

    bridge.send(rpc(CMD_STATE))
    state = None
    for event in bridge.read(3):
        if event[0] == "packet" and event[1] == TYPE_STATE:
            state = event[2][0]
            break
    if state is None:
        print("The bridge does not answer. Is it flashed, and is this the right port?")
        return 1
    print(f"Bridge found ({STATES.get(state, state)}). Looking for Wi-Fi networks...")

    bridge.send(rpc(CMD_SCAN))
    networks: dict[str, int] = {}
    for event in bridge.read(15):
        if event[0] == "packet" and event[1] == TYPE_RESULT and event[2][0] == CMD_SCAN:
            found = result_strings(event[2])
            if not found:
                break
            if len(found) >= 2 and found[0]:
                networks[found[0]] = max(int(found[1]), networks.get(found[0], -999))
    for name, rssi in sorted(networks.items(), key=lambda item: -item[1]):
        print(f"  {name:32} {rssi} dBm")

    ssid = input("Wi-Fi network name: ").strip()
    password = getpass.getpass("Wi-Fi password (not shown): ")
    data = bytes([len(ssid.encode())]) + ssid.encode() + bytes([len(password.encode())]) + password.encode()
    bridge.send(rpc(CMD_WIFI, data))
    password = data = None

    print("Connecting...")
    address = None
    for event in bridge.read(40):
        if event[0] == "line":
            match = re.search(r"IP Address: *([0-9.]+)", event[1])
            if match:
                address = match.group(1)
        elif event[1] == TYPE_ERROR and event[2] and event[2][0]:
            print("The bridge says:", ERRORS.get(event[2][0], event[2][0]))
            return 1
        elif event[1] == TYPE_STATE and event[2][0] == 4:
            print("Connected.")
        elif event[1] == TYPE_RESULT and event[2][0] == CMD_WIFI:
            urls = [url for url in result_strings(event[2]) if url]
            if urls:
                print("Bridge page:", ", ".join(urls))
            break
    if address is None:
        for event in bridge.read(5):
            if event[0] == "line" and (match := re.search(r"IP Address: *([0-9.]+)", event[1])):
                address = match.group(1)
                break
    print("Bridge address:", address or "unknown (see the router's device list)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
