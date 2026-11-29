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

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

log = logging.getLogger(__name__)

WRITE_UUID = "0000fa02-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000fa03-0000-1000-8000-00805f9b34fb"
NAME_PREFIX = "LED_BLE_"

KIND_PNG = 0x02
KIND_GIF = 0x03
_TAIL = {KIND_PNG: b"\x00\x65", KIND_GIF: b"\x02\x65"}
_WINDOW = 12 * 1024


class PanelError(RuntimeError):
    pass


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
    def __init__(self, address: str = "", chunk_size: int = 244, fast_write: bool = True,
                 ack_timeout: float = 10.0) -> None:
        # Commands replayed after every (re)connection, e.g. the brightness.
        self.after_connect: list[bytes] = []
        self.address = address
        self.found_address: str | None = None
        self.chunk_size = chunk_size
        self.fast_write = fast_write
        self.ack_timeout = ack_timeout
        self.device_type: int | None = None
        self.mtu: int | None = None
        self.last_upload: dict | None = None
        self._client: BleakClient | None = None
        self._lock = asyncio.Lock()
        self._notes: asyncio.Queue[bytes] = asyncio.Queue()

    # ---- connection -------------------------------------------------------

    @property
    def connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    def configure(self, address: str, chunk_size: int, fast_write: bool) -> None:
        if address != self.address:
            self.address = address
            self.found_address = None
            if self._client is not None:
                asyncio.get_running_loop().create_task(self.close())
        self.chunk_size = chunk_size
        self.fast_write = fast_write

    def _on_notify(self, _char, data: bytearray) -> None:
        log.debug("notify %s", bytes(data).hex(" "))
        self._notes.put_nowait(bytes(data))

    def _on_disconnect(self, _client) -> None:
        log.info("panel disconnected")

    def _drain(self) -> None:
        while not self._notes.empty():
            self._notes.get_nowait()

    async def _drop(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass
        self._drain()

    async def _find(self):
        if self.address:
            return await BleakScanner.find_device_by_address(self.address, timeout=15.0)
        device = await BleakScanner.find_device_by_filter(
            lambda d, adv: (adv.local_name or d.name or "").startswith(NAME_PREFIX), timeout=15.0
        )
        if device is not None:
            self.found_address = device.address
            log.info("found panel %s (%s)", device.address, device.name)
        return device

    async def _connect(self) -> None:
        last: BaseException | None = None
        for attempt in range(1, 5):
            try:
                device = await self._find()
                if device is None:
                    raise PanelError("panel not found (off, out of range, or held by the phone app?)")
                client = BleakClient(device, timeout=20.0, disconnected_callback=self._on_disconnect)
                await client.connect()
                self._client = client
                acquire = getattr(client._backend, "_acquire_mtu", None)  # BlueZ reports 23 until acquired
                if acquire is not None:
                    try:
                        await acquire()
                    except Exception as error:
                        log.debug("MTU acquire failed: %s", error)
                self.mtu = client.mtu_size
                await client.start_notify(NOTIFY_UUID, self._on_notify)
                await self._handshake()
                log.info("connected to %s (device type 0x%02x, MTU %s)",
                         device.address, self.device_type or 0, self.mtu)
                return
            except asyncio.CancelledError:
                if _real_cancel():
                    await self._drop()
                    raise
                last = PanelError("the OS aborted the Bluetooth operation")
            except (BleakError, OSError, TimeoutError, PanelError) as error:
                last = error
            await self._drop()
            log.warning("connect attempt %d failed: %s", attempt, last)
            await asyncio.sleep(2 * attempt)
        raise PanelError(f"cannot connect to the panel: {last}")

    async def _handshake(self) -> None:
        now = datetime.now()
        self._drain()
        await self._client.write_gatt_char(
            WRITE_UUID, bytes([8, 0, 1, 0x80, now.hour, now.minute, now.second, 0]), response=False
        )
        info = await self._expect(lambda d: len(d) >= 5 and d[2:4] == b"\x01\x80", 5.0)
        self.device_type = info[4]
        await self._client.write_gatt_char(WRITE_UUID, bytes.fromhex("04000580"), response=False)
        try:
            await self._expect(lambda d: d[2:4] == b"\x05\x80", 3.0)
        except TimeoutError:
            log.debug("no reply to the second handshake step")
        for command in self.after_connect:
            await self._client.write_gatt_char(WRITE_UUID, command, response=True)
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
        # fast_write skips the per-chunk confirmation; the panel's CRC check and
        # final ack still catch a corrupted upload (then _run retries once).
        size = self.chunk_size
        if self.mtu and self.mtu > 23:
            size = min(size, self.mtu - 3)
        for i in range(0, len(data), size):
            await self._client.write_gatt_char(WRITE_UUID, data[i : i + size], response=not self.fast_write)

    async def _run(self, op: Callable[[], Awaitable[None]]) -> None:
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
                except (BleakError, OSError, TimeoutError, PanelError) as exc:
                    error = exc
                log.warning("panel operation failed (attempt %d): %r", attempt, error)
                await self._drop()
                if attempt == 2:
                    raise PanelError(str(error) or error.__class__.__name__) from None

    # ---- public API -------------------------------------------------------

    async def send_png(self, data: bytes) -> None:
        await self._send_file(KIND_PNG, data)

    async def send_gif(self, data: bytes) -> None:
        await self._send_file(KIND_GIF, data)

    async def _send_file(self, kind: int, payload: bytes) -> None:
        windows = frame_bytes(kind, payload)

        def is_status(d: bytes) -> bool:
            # frame acks are `05 00 KK 00 SS`; command replies are `05 00 CC 80 SS` (e.g. brightness)
            return len(d) == 5 and d[0] == 0x05 and d[1] == 0x00 and d[3] == 0x00

        async def op() -> None:
            self._drain()
            start = time.monotonic()
            for index, window in enumerate(windows):
                await self._write(window)
                final = index == len(windows) - 1
                # Unconfirmed writes return once queued (BlueZ), so the bytes may still be
                # in flight: allow ~1 KB/s on top of the base timeout.
                timeout = self.ack_timeout + (len(window) / 1000 if self.fast_write else 0)
                while True:
                    ack = await self._expect(is_status, timeout)
                    if ack[2] != kind:
                        raise PanelError(f"panel rejected the frame ({ack.hex(' ')})")
                    if ack[4] == 3 or (not final and ack[4] in (0, 1)):
                        break
            elapsed = time.monotonic() - start
            self.last_upload = {"bytes": len(payload), "seconds": round(elapsed, 2)}
            log.info("sent %s %d B in %.1fs", "GIF" if kind == KIND_GIF else "PNG", len(payload), elapsed)

        await self._run(op)

    async def send_text(self, record: bytes) -> None:
        """Send a native text record; the panel scrolls it on its own."""
        frame = text_frame(record)

        async def op() -> None:
            self._drain()
            start = time.monotonic()
            for command in TEXT_OPEN:
                await self._client.write_gatt_char(WRITE_UUID, command, response=False)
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
        async def op() -> None:
            self._drain()
            await self._client.write_gatt_char(WRITE_UUID, payload, response=True)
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
