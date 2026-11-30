"""How actionLED reaches the panel's two GATT characteristics.

Two links share one small interface (open, write, close, connected, address, mtu):
- LocalLink: a Bluetooth adapter on this machine, through bleak (BlueZ in the container);
- BridgeLink: an ESPHome Bluetooth proxy on the network, such as the M5Stack Atom
  Lite flashed with bridge/actionled-bridge.yaml, through the ESPHome native API.
  A proxy serves one API client at a time: it must not be added to Home Assistant.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from aioesphomeapi import APIClient, APIConnectionError, BluetoothProxyFeature
from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

log = logging.getLogger(__name__)

WRITE_UUID = "0000fa02-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000fa03-0000-1000-8000-00805f9b34fb"
CCCD_UUID = "00002902-0000-1000-8000-00805f9b34fb"
NAME_PREFIX = "LED_BLE_"
NOT_FOUND = "panel not found (off, out of range, or held by the phone app?)"

Notify = Callable[[bytes], None]


class PanelError(RuntimeError):
    pass


# Errors that mean "the link is broken": drop it, reconnect, retry.
TRANSPORT_ERRORS = (BleakError, APIConnectionError, OSError, TimeoutError, PanelError)


def mac_to_int(mac: str) -> int:
    return int(mac.replace(":", "").replace("-", ""), 16)


def int_to_mac(value: int) -> str:
    return ":".join(f"{(value >> shift) & 0xFF:02X}" for shift in range(40, -1, -8))


def local_name(data: bytes) -> str:
    """The (short or complete) local name in raw advertising data, or ''."""
    i = 0
    while i + 1 < len(data):
        size = data[i]
        if size == 0:
            break
        if data[i + 1] in (0x08, 0x09):
            return data[i + 2 : i + 1 + size].decode("utf-8", "replace")
        i += 1 + size
    return ""


class LocalLink:
    def __init__(self, address: str = "") -> None:
        self.wanted = address
        self.address: str | None = None
        self.mtu: int | None = None
        self.via = "local Bluetooth"
        self._client: BleakClient | None = None

    @property
    def connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    async def open(self, on_notify: Notify, on_disconnect: Callable[[], None]) -> None:
        if self.wanted:
            device = await BleakScanner.find_device_by_address(self.wanted, timeout=15.0)
        else:
            device = await BleakScanner.find_device_by_filter(
                lambda d, adv: (adv.local_name or d.name or "").startswith(NAME_PREFIX), timeout=15.0
            )
            if device is not None:
                log.info("found panel %s (%s)", device.address, device.name)
        if device is None:
            raise PanelError(NOT_FOUND)
        self.address = device.address
        client = BleakClient(device, timeout=20.0, disconnected_callback=lambda _client: on_disconnect())
        await client.connect()
        self._client = client
        acquire = getattr(client._backend, "_acquire_mtu", None)  # BlueZ reports 23 until acquired
        if acquire is not None:
            try:
                await acquire()
            except Exception as error:
                log.debug("MTU acquire failed: %s", error)
        self.mtu = client.mtu_size
        await client.start_notify(NOTIFY_UUID, lambda _char, data: on_notify(bytes(data)))

    async def write(self, data: bytes, response: bool) -> None:
        if self._client is None:
            raise PanelError("the panel is not connected")
        await self._client.write_gatt_char(WRITE_UUID, data, response=response)

    async def close(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass


class BridgeLink:
    def __init__(self, bridge: str, address: str = "") -> None:
        host, _, port = bridge.strip().partition(":")  # "host" or "host:port"
        self.host = host
        self.port = int(port or 6053)
        self.wanted = mac_to_int(address) if address else None
        self.address: str | None = None
        self.mtu: int | None = None
        self.rssi: int | None = None
        self.via = f"bridge {self.host}"
        self._api: APIClient | None = None
        self._ble = 0  # panel address as the API wants it
        self._write = 0  # FA02 handle
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    async def open(self, on_notify: Notify, on_disconnect: Callable[[], None]) -> None:
        api = APIClient(self.host, self.port, None, client_info="actionLED")
        self._api = api

        async def on_stop(_expected: bool) -> None:
            if self._connected:
                self._connected = False
                log.warning("lost the connection to the bridge %s", self.host)
                on_disconnect()

        await asyncio.wait_for(api.connect(on_stop=on_stop, login=True), 15.0)
        info = await api.device_info()
        flags = info.bluetooth_proxy_feature_flags_compat(api.api_version)
        if not flags & BluetoothProxyFeature.ACTIVE_CONNECTIONS:
            raise PanelError(f"{self.host} is not an ESPHome Bluetooth proxy with active connections")

        # Subscribing also makes us the proxy's client: it sends connection and GATT
        # replies to the subscribed API connection only.
        found: asyncio.Future = asyncio.get_running_loop().create_future()

        def on_advertisements(response) -> None:
            for adv in response.advertisements:
                if found.done():
                    return
                if (adv.address == self.wanted if self.wanted is not None
                        else local_name(adv.data).startswith(NAME_PREFIX)):
                    found.set_result(adv)

        api.subscribe_bluetooth_le_raw_advertisements(on_advertisements)
        try:
            adv = await asyncio.wait_for(found, 20.0)
        except TimeoutError:
            raise PanelError(f"{NOT_FOUND}; looked through {self.via}") from None
        self._ble, self.address, self.rssi = adv.address, int_to_mac(adv.address), adv.rssi
        if self.wanted is None:
            log.info("found panel %s through %s (%s dBm)", self.address, self.via, adv.rssi)

        failed: list[int] = []

        def on_state(connected: bool, mtu: int, error: int) -> None:
            if connected:
                self.mtu = mtu
                return
            failed.append(error)
            if self._connected:
                self._connected = False
                on_disconnect()

        await api.bluetooth_device_connect(self._ble, on_state, timeout=20.0, feature_flags=flags,
                                           has_cache=False, address_type=adv.address_type)
        if failed:
            raise PanelError(f"the bridge could not connect to the panel (error {failed[0]})")
        notify = cccd = None
        for service in (await api.bluetooth_gatt_get_services(self._ble)).services:
            for char in service.characteristics:
                if char.uuid.lower() == WRITE_UUID:
                    self._write = char.handle
                elif char.uuid.lower() == NOTIFY_UUID:
                    notify = char.handle
                    cccd = next((d.handle for d in char.descriptors if d.uuid.lower() == CCCD_UUID), None)
        if not self._write or notify is None:
            raise PanelError("the device has no FA02/FA03 characteristics: not an iPixel-family panel?")
        await api.bluetooth_gatt_start_notify(self._ble, notify, lambda _handle, data: on_notify(bytes(data)))
        if flags & BluetoothProxyFeature.REMOTE_CACHING and cccd is not None:
            # With remote caching the proxy leaves enabling notifications to its client.
            await api.bluetooth_gatt_write_descriptor(self._ble, cccd, b"\x01\x00")
        self._connected = True

    async def write(self, data: bytes, response: bool) -> None:
        if not self._connected or self._api is None:
            raise PanelError("the panel is not connected")
        await self._api.bluetooth_gatt_write(self._ble, self._write, data, response, timeout=10.0)

    async def close(self) -> None:
        api, self._api = self._api, None
        self._connected = False
        if api is None:
            return
        if self._ble:
            try:
                await asyncio.wait_for(api.bluetooth_device_disconnect(self._ble), 5.0)
            except Exception:
                pass
        try:
            await api.disconnect()
        except Exception:
            pass


def make_link(bridge: str, address: str) -> LocalLink | BridgeLink:
    return BridgeLink(bridge, address) if bridge.strip() else LocalLink(address)
