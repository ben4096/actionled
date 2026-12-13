"""Bluetooth transport for BK Light ACT1025 (and other iPixel-family) LED panels.

Protocol notes, checked on a real ACT1025 (64x16):
- write to FA02, replies arrive as notifications on FA03;
- open: `08 00 01 80 HH MM SS 00` (sets the clock, replies with device info,
  byte 4 = device type, 0x83 = 64x16), then `04 00 05 80`;
- file frame: len(2 LE) + kind + 00 + option + size(4 LE) + crc32(4 LE) + tail + data,
  split in 12 KB windows (option 0 for the first window, 2 for the next ones);
  PNG: kind 02, tail `00 65`, final ack `05 00 02 00 03`;
  GIF: kind 03, tail `02 65`, final ack `05 00 03 00 03`;
- native text (the panel scrolls it itself): `05 00 12 80 07`, `07 00 08 80 01 00 03`,
  then len(2 LE) + `00 01 00` + size(4 LE) + crc32(4 LE) + `00 65` + text record
  (see render.encode_text_record), as validated by the Bk-Light-AppBypass project;
- the panel acks some frames it does not display (e.g. iPixel-style text frames
  with a slot byte instead of `00 65`), so an ack alone proves nothing.
"""

from __future__ import annotations

import asyncio
import binascii
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import datetime

from .links import TRANSPORT_ERRORS, PanelError, make_link

log = logging.getLogger(__name__)

KIND_PNG = 0x02
KIND_GIF = 0x03
_TAIL = {KIND_PNG: b"\x00\x65", KIND_GIF: b"\x02\x65"}
_WINDOW = 12 * 1024
# Fast writes are not confirmed, and some get lost when too many are on their way. Confirming
# one in PACE keeps that number low, for a speed close to fully unconfirmed writes.
_PACE = 6
SLOW = 13_000  # bytes per second one can count on
LATENCY = 0.4  # from the last byte sent to the first picture (measured)


class Interrupted(Exception):
    """An upload was given up half way, on purpose, to let something more urgent through."""


def _real_cancel() -> bool:
    """True if our own task is being cancelled (as opposed to the OS aborting a BLE operation)."""
    task = asyncio.current_task()
    return task is not None and task.cancelling() > 0


def frame_bytes(kind: int, payload: bytes) -> list[bytes]:
    """Build the framed windows for a PNG or GIF payload."""
    size = len(payload).to_bytes(4, "little")
    crc = binascii.crc32(payload).to_bytes(4, "little")
    chunks = [payload[i : i + _WINDOW] for i in range(0, len(payload), _WINDOW)] or [b""]
    out = []
    for index, chunk in enumerate(chunks):
        body = bytes([kind, 0x00, 0x00 if index == 0 else 0x02]) + size + crc + _TAIL[kind] + chunk
        out.append((len(body) + 2).to_bytes(2, "little") + body)
    return out


def text_frame(record: bytes) -> bytes:
    body = b"\x00\x01\x00" + len(record).to_bytes(4, "little")
    body += binascii.crc32(record).to_bytes(4, "little") + b"\x00\x65" + record
    return (len(body) + 2).to_bytes(2, "little") + body


TEXT_OPEN = (bytes.fromhex("0500128007"), bytes.fromhex("07000880010003"))


class Panel:
    def __init__(self, address: str = "", chunk_size: int = 512, fast_write: bool = True,
                 ack_timeout: float = 10.0, bridge: str = "") -> None:
        # Commands replayed after every (re)connection, e.g. the brightness.
        self.after_connect: list[bytes] = []
        self.address = address
        self.bridge = bridge  # ESPHome Bluetooth proxy "host[:port]"; empty: local adapter
        self.found_address: str | None = None
        self.via: str | None = None
        self.chunk_size = chunk_size
        self.fast_write = fast_write
        self.ack_timeout = ack_timeout
        self.device_type: int | None = None
        self.mtu: int | None = None
        self.last_upload: dict | None = None
        # Set it to stop an upload sent with yielding=True; whoever sends the next thing clears it.
        self.interrupt = asyncio.Event()
        self._link = None
        self._lock = asyncio.Lock()
        self._notes: asyncio.Queue[bytes] = asyncio.Queue()

    # ---- connection -------------------------------------------------------

    @property
    def connected(self) -> bool:
        return self._link is not None and self._link.connected

    def configure(self, address: str, chunk_size: int, fast_write: bool, bridge: str = "") -> None:
        if address != self.address or bridge != self.bridge:
            self.address = address
            self.bridge = bridge
            self.found_address = None
            if self._link is not None:
                asyncio.get_running_loop().create_task(self.close())
        self.chunk_size = chunk_size
        self.fast_write = fast_write

    def _on_notify(self, data: bytes) -> None:
        log.debug("notify %s", data.hex(" "))
        self._notes.put_nowait(data)

    def _on_disconnect(self) -> None:
        log.info("panel disconnected")

    def _drain(self) -> None:
        while not self._notes.empty():
            self._notes.get_nowait()

    async def _drop(self) -> None:
        link, self._link = self._link, None
        if link is not None:
            await link.close()
        self._drain()

    async def _connect(self) -> None:
        last: BaseException | None = None
        for attempt in range(1, 5):
            try:
                self._link = link = make_link(self.bridge, self.address)
                self.via = link.via
                await link.open(self._on_notify, self._on_disconnect)
                self.mtu = link.mtu
                if not self.address:
                    self.found_address = link.address
                await self._handshake()
                log.info("connected to %s through %s (device type 0x%02x, MTU %s)",
                         link.address, link.via, self.device_type or 0, self.mtu)
                return
            except asyncio.CancelledError:
                if _real_cancel():
                    await self._drop()
                    raise
                last = PanelError("the OS aborted the Bluetooth operation")
            except TRANSPORT_ERRORS as error:
                last = error
            await self._drop()
            log.warning("connect attempt %d failed: %s", attempt, last)
            await asyncio.sleep(2 * attempt)
        raise PanelError(f"cannot connect to the panel: {last}")

    async def _handshake(self) -> None:
        now = datetime.now()
        self._drain()
        await self._link.write(bytes([8, 0, 1, 0x80, now.hour, now.minute, now.second, 0]), False)
        info = await self._expect(lambda d: len(d) >= 5 and d[2:4] == b"\x01\x80", 5.0)
        self.device_type = info[4]
        await self._link.write(bytes.fromhex("04000580"), False)
        try:
            await self._expect(lambda d: d[2:4] == b"\x05\x80", 3.0)
        except TimeoutError:
            log.debug("no reply to the second handshake step")
        for command in self.after_connect:
            await self._link.write(command, True)
            try:  # consume the reply so it cannot be mistaken for a frame ack later
                reply = await self._expect(lambda d: d[2:4] == command[2:4], 2.0)
                log.info("after connect: %s -> %s", command.hex(" "), reply.hex(" "))
            except TimeoutError:
                log.info("after connect: %s (no reply)", command.hex(" "))

    async def close(self) -> None:
        async with self._lock:
            await self._drop()

    # ---- low level --------------------------------------------------------

    async def _expect(self, match: Callable[[bytes], bool], timeout: float) -> bytes:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise TimeoutError("no reply from the panel")
            data = await asyncio.wait_for(self._notes.get(), remaining)
            if match(data):
                return data
            log.debug("ignored notification %s", data.hex(" "))

    async def _write(self, data: bytes) -> None:
        # fast_write skips most per-chunk confirmations; the panel's CRC check and
        # final ack still catch a corrupted upload (then _run retries once).
        size = self.chunk_size
        if self.mtu and self.mtu > 23:
            size = min(size, self.mtu - 3)
        for n, i in enumerate(range(0, len(data), size), start=1):
            confirm = not self.fast_write or n % _PACE == 0
            await self._link.write(data[i : i + size], confirm)

    async def _run(self, op: Callable[[], Awaitable[None]], yielding: bool = False) -> None:
        """Run op with the lock held; reconnect and retry once on a transport error."""
        async with self._lock:
            for attempt in (1, 2):
                try:
                    if not self.connected:
                        await self._drop()
                        await self._connect()
                    await op()
                    return
                except asyncio.CancelledError:
                    if _real_cancel():
                        raise
                    error: BaseException = PanelError("the OS aborted the Bluetooth operation")
                except TRANSPORT_ERRORS as exc:
                    error = exc
                log.warning("panel operation failed (attempt %d): %r", attempt, error)
                await self._drop()
                if yielding and self.interrupt.is_set():
                    raise Interrupted  # no second try while something urgent waits
                if attempt == 2:
                    raise PanelError(str(error) or error.__class__.__name__) from None

    # ---- public API -------------------------------------------------------

    async def send_png(self, data: bytes) -> None:
        await self._send_file(KIND_PNG, data)

    async def send_gif(self, data: bytes, yielding: bool = False, start_at: float | None = None) -> None:
        """yielding: raise Interrupted as soon as self.interrupt is set (a long film must not hold up an alert).

        start_at (time.monotonic()): when the film must begin. The panel plays a file once it has all of it,
        so its last part is kept back until then. Raises Interrupted if there is not enough time left.
        """
        await self._send_file(KIND_GIF, data, yielding, start_at)

    async def _send_file(self, kind: int, payload: bytes, yielding: bool = False,
                         start_at: float | None = None) -> None:
        windows = frame_bytes(kind, payload)

        def is_status(d: bytes) -> bool:
            # frame acks are `05 00 KK 00 SS`; command replies are `05 00 CC 80 SS` (e.g. brightness)
            return len(d) == 5 and d[0] == 0x05 and d[1] == 0x00 and d[3] == 0x00

        async def op() -> None:
            self._drain()
            start = time.monotonic()
            if start_at is not None and start + len(payload) / SLOW > start_at:
                log.warning("too late to start a film on time")
                raise Interrupted
            for index, window in enumerate(windows):
                if start_at is not None and index == len(windows) - 1:
                    speed = index * len(windows[0]) / max(0.1, time.monotonic() - start)
                    wait = start_at - len(window) / speed - LATENCY - time.monotonic()
                    log.info("film ready, %.1fs early", wait)
                    try:
                        await asyncio.wait_for(self.interrupt.wait() if yielding else asyncio.Event().wait(), max(0, wait))
                    except TimeoutError:
                        pass
                if yielding and self.interrupt.is_set():
                    # Between two windows the panel is not waiting for any byte: it takes a new file.
                    log.info("gave up a %d KB film after %d of %d parts: something urgent is waiting",
                             len(payload) // 1024, index, len(windows))
                    raise Interrupted
                await self._write(window)
                final = index == len(windows) - 1
                while True:
                    # Nearly every byte has arrived by now: no ack means the frame is lost.
                    ack = await self._expect(is_status, self.ack_timeout)
                    if ack[2] != kind:
                        raise PanelError(f"panel rejected the frame ({ack.hex(' ')})")
                    if ack[4] == 3 or (not final and ack[4] in (0, 1)):
                        break
            elapsed = time.monotonic() - start
            self.last_upload = {"bytes": len(payload), "seconds": round(elapsed, 2)}
            log.info("sent %s %d B in %.1fs", "GIF" if kind == KIND_GIF else "PNG", len(payload), elapsed)

        await self._run(op, yielding)

    async def send_text(self, record: bytes) -> None:
        """Send a native text record; the panel scrolls it on its own."""
        frame = text_frame(record)

        async def op() -> None:
            self._drain()
            start = time.monotonic()
            for command in TEXT_OPEN:
                await self._link.write(command, False)
                await asyncio.sleep(0.06)
            await self._write(frame)
            try:
                ack = await self._expect(lambda d: len(d) == 5 and d[0] == 0x05 and d[3] != 0x80,
                                         4.0 + len(frame) / 1000)
                log.info("sent native text %d B in %.1fs (ack %s)", len(frame), time.monotonic() - start,
                         ack.hex(" "))
            except TimeoutError:
                # The reference sender never waits for one: not an error, just unknown.
                log.info("sent native text %d B (no ack)", len(frame))
            self.last_upload = {"bytes": len(frame), "seconds": round(time.monotonic() - start, 2)}

        await self._run(op)

    async def _command(self, payload: bytes, label: str) -> None:
        if self._lock.locked():
            self.interrupt.set()  # brightness, screen off: do not wait for the end of a film either

        async def op() -> None:
            self._drain()
            await self._link.write(payload, True)
            try:
                reply = await self._expect(lambda d: d[2:4] == payload[2:4], 1.5)
                log.info("%s: reply %s", label, reply.hex(" "))
            except TimeoutError:
                log.info("%s: sent (no reply)", label)

        await self._run(op)

    @staticmethod
    def brightness_command(level: int) -> bytes:
        return bytes([5, 0, 4, 0x80, max(0, min(100, int(level)))])

    async def set_brightness(self, level: int) -> None:
        await self._command(self.brightness_command(level), f"brightness {level}")

    async def set_power(self, on: bool) -> None:
        await self._command(bytes([5, 0, 7, 1, 1 if on else 0]), f"power {'on' if on else 'off'}")
