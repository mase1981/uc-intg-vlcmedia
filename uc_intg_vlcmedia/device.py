"""
VLC device (HTTP interface polling).

:copyright: (c) 2025 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

import asyncio
import logging
import time
from typing import Any, Dict, Optional

from ucapi_framework import DeviceEvents, PollingDevice

from uc_intg_vlcmedia.client import VLCClient
from uc_intg_vlcmedia.config import VLCConfig

_LOG = logging.getLogger(__name__)

_POLL_INTERVAL = 3
_RETRY_DELAY = 10


class VLCDevice(PollingDevice):
    def __init__(self, device_config: VLCConfig, **kwargs: Any) -> None:
        super().__init__(device_config, poll_interval=_POLL_INTERVAL, **kwargs)
        self._device_config = device_config
        self._client = VLCClient(device_config.host, device_config.port, device_config.password)
        self._connect_lock = asyncio.Lock()
        self._client_lock = asyncio.Lock()
        self._state = "UNAVAILABLE"
        self._status: Optional[Dict[str, Any]] = None
        self._retry_at = 0.0

    @property
    def identifier(self) -> str:
        return self._device_config.identifier

    @property
    def name(self) -> str:
        return self._device_config.device_name

    @property
    def address(self) -> str:
        return self._device_config.host

    @property
    def log_id(self) -> str:
        return f"{self.name} ({self.address})"

    @property
    def state(self) -> str:
        return self._state

    @property
    def client(self) -> VLCClient:
        return self._client

    @property
    def status(self) -> Optional[Dict[str, Any]]:
        return self._status

    async def connect(self) -> bool:
        async with self._connect_lock:
            return await super().connect()

    async def establish_connection(self) -> None:
        await self.refresh()

    async def poll_device(self) -> None:
        if self._state == "UNAVAILABLE" and time.monotonic() < self._retry_at:
            return
        await self.refresh()

    async def refresh(self) -> None:
        async with self._client_lock:
            status = await self._client.get_status()
        if status is not None:
            if self._state == "UNAVAILABLE":
                _LOG.info("[%s] VLC reachable", self.log_id)
            self._status = status
            self._state = "ON"
        else:
            if self._state != "UNAVAILABLE":
                _LOG.warning("[%s] VLC unreachable", self.log_id)
                self.events.emit(DeviceEvents.DISCONNECTED, self.identifier)
            self._state = "UNAVAILABLE"
            self._retry_at = time.monotonic() + _RETRY_DELAY
        self.push_update()

    async def disconnect(self) -> None:
        async with self._connect_lock:
            await super().disconnect()
            self._state = "UNAVAILABLE"
            async with self._client_lock:
                await self._client.disconnect()
