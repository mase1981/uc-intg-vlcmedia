"""
VLC HTTP API client for media control and metadata retrieval.

:copyright: (c) 2025 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

import base64
import json
import logging
from typing import Any, Dict, Optional

import aiohttp

_LOG = logging.getLogger(__name__)


class VLCClient:
    """VLC HTTP API client."""

    def __init__(self, host: str, port: int, password: str):
        self.host = host
        self.port = port
        self.password = password
        self.base_url = f"http://{host}:{port}"

        auth_b64 = base64.b64encode(f":{password}".encode("utf-8")).decode("ascii")
        self.headers = {"Authorization": f"Basic {auth_b64}"}

        self._is_connected = False
        self._session: Optional[aiohttp.ClientSession] = None
        self._stored_volume = 256

    def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers=self.headers)
        return self._session

    async def connect(self) -> bool:
        """Test connection to VLC HTTP interface."""
        return await self.get_status() is not None

    async def disconnect(self) -> None:
        self._is_connected = False
        if self._session and not self._session.closed:
            await self._session.close()
        self._session = None

    async def get_status(self) -> Optional[Dict[str, Any]]:
        """Get current playback status and metadata."""
        try:
            async with self._get_session().get(
                f"{self.base_url}/requests/status.json",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as response:
                if response.status != 200:
                    _LOG.debug("Failed to get status: HTTP %d", response.status)
                    self._is_connected = False
                    return None
                text = await response.text()
                try:
                    status = json.loads(text)
                except json.JSONDecodeError:
                    _LOG.debug("VLC returned invalid JSON - check the HTTP interface is enabled")
                    self._is_connected = False
                    return None
                if not isinstance(status, dict):
                    self._is_connected = False
                    return None
                self._is_connected = True
                return status
        except Exception as e:
            _LOG.debug("Error getting status: %s", e)
            self._is_connected = False
            return None

    async def get_album_art(self) -> Optional[bytes]:
        """Get current media album artwork as bytes."""
        try:
            async with self._get_session().get(
                f"{self.base_url}/art", timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status == 200:
                    return await response.read()
                return None
        except Exception as e:
            _LOG.debug("Error getting album art: %s", e)
            return None

    def get_album_art_url(self) -> str:
        return f"{self.base_url}/art"

    async def send_command(self, command: str, params: Dict[str, Any] = None) -> bool:
        """Send a command to VLC."""
        try:
            url = f"{self.base_url}/requests/status.json?command={command}"
            if params:
                for key, value in params.items():
                    url += f"&{key}={value}"

            _LOG.debug("Sending VLC command: %s", command)
            async with self._get_session().get(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status == 200:
                    return True
                _LOG.warning("Command '%s' failed: HTTP %d", command, response.status)
                return False
        except Exception as e:
            _LOG.warning("Error sending command '%s': %s", command, e)
            return False

    async def play(self) -> bool:
        return await self.send_command("pl_forceresume")

    async def pause(self) -> bool:
        return await self.send_command("pl_forcepause")

    async def play_pause_toggle(self) -> bool:
        return await self.send_command("pl_pause")

    async def stop(self) -> bool:
        return await self.send_command("pl_stop")

    async def next_track(self) -> bool:
        return await self.send_command("pl_next")

    async def previous_track(self) -> bool:
        return await self.send_command("pl_previous")

    async def seek(self, position_seconds: int) -> bool:
        return await self.send_command("seek", {"val": position_seconds})

    async def seek_relative(self, offset_seconds: int) -> bool:
        prefix = "+" if offset_seconds > 0 else ""
        return await self.send_command("seek", {"val": f"{prefix}{offset_seconds}"})

    async def set_volume(self, volume: int) -> bool:
        """Set volume from 0-100 (VLC uses 0-512, where 256 = 100%)."""
        vlc_volume = int((volume / 100) * 512)
        return await self.send_command("volume", {"val": vlc_volume})

    async def volume_up(self) -> bool:
        return await self.send_command("volume", {"val": "+20"})

    async def volume_down(self) -> bool:
        return await self.send_command("volume", {"val": "-20"})

    async def mute_toggle(self) -> bool:
        """VLC has no direct mute toggle in the HTTP API."""
        status = await self.get_status()
        if status:
            if status.get("volume", 256) == 0:
                return await self.send_command("volume", {"val": "256"})
            return await self.send_command("volume", {"val": "0"})
        return False

    async def mute(self) -> bool:
        status = await self.get_status()
        if status:
            current_volume = status.get("volume", 256)
            if current_volume > 0:
                self._stored_volume = current_volume
                return await self.send_command("volume", {"val": "0"})
        return False

    async def unmute(self) -> bool:
        return await self.send_command("volume", {"val": str(self._stored_volume)})

    async def clear_playlist(self) -> bool:
        return await self.send_command("pl_empty")

    async def shuffle_toggle(self) -> bool:
        return await self.send_command("pl_random")

    async def repeat_toggle(self) -> bool:
        return await self.send_command("pl_repeat")

    async def loop_toggle(self) -> bool:
        return await self.send_command("pl_loop")

    async def fullscreen_toggle(self) -> bool:
        return await self.send_command("fullscreen")

    @property
    def is_connected(self) -> bool:
        return self._is_connected
