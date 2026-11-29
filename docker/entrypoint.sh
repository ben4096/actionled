#!/bin/sh
set -e

mkdir -p "${ACTIONLED_DATA:-/config}"
chown "${PUID:-99}:${PGID:-100}" "${ACTIONLED_DATA:-/config}" 2>/dev/null || true

if [ "$1" != "serve" ]; then
    exec python -m actionled "$@"
fi

if [ ! -d /sys/class/bluetooth ] || [ -z "$(ls /sys/class/bluetooth 2>/dev/null)" ]; then
    echo "WARNING: no Bluetooth adapter visible (/sys/class/bluetooth is empty)."
    echo "         Plug a BLE dongle into the host, and make sure no VM holds it."
fi

# Private D-Bus system bus + BlueZ daemon for bleak.
mkdir -p /run/dbus
rm -f /run/dbus/pid /run/dbus/system_bus_socket
dbus-uuidgen --ensure
dbus-daemon --system --fork
/usr/libexec/bluetooth/bluetoothd --noplugin=sap,input,hog &
sleep 2
timeout 5 bluetoothctl power on >/dev/null 2>&1 || echo "WARNING: could not power on the Bluetooth adapter"

exec python -m actionled serve
