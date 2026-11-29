FROM python:3.13-slim-bookworm

# bluez + dbus: Bluetooth stack run inside the container (the host needs none).
# fonts-dejavu-core: open fonts used to draw the panel frames. tzdata: local time for the clock.
RUN apt-get update \
    && apt-get install -y --no-install-recommends bluez dbus fonts-dejavu-core tzdata tini curl \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    ACTIONLED_DATA=/config \
    ACTIONLED_PORT=8770 \
    TZ=Europe/Paris \
    PUID=99 \
    PGID=100

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY actionled/ ./actionled/
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

VOLUME ["/config"]
EXPOSE 8770

HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${ACTIONLED_PORT}/api/status" >/dev/null || exit 1

# Bluetooth sockets only work in the host network namespace: run with --network host
# and --cap-add NET_ADMIN --cap-add NET_RAW (see unraid/my-actionled.xml).
ENTRYPOINT ["/usr/bin/tini", "--", "/entrypoint.sh"]
CMD ["serve"]
