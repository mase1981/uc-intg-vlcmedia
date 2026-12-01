"""
VLC media player entity implementation.

:copyright: (c) 2025 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

import asyncio
import logging
from typing import Any, Dict

from ucapi import StatusCodes
from ucapi.media_player import Attributes, Commands, DeviceClasses, Features, RepeatMode, States
from ucapi_framework import MediaPlayerEntity

from uc_intg_vlcmedia.config import VLCConfig
from uc_intg_vlcmedia.device import VLCDevice

_LOG = logging.getLogger(__name__)

FEATURES = [
    Features.PLAY_PAUSE,
    Features.STOP,
    Features.NEXT,
    Features.PREVIOUS,
    Features.VOLUME,
    Features.VOLUME_UP_DOWN,
    Features.MUTE_TOGGLE,
    Features.UNMUTE,
    Features.MUTE,
    Features.SEEK,
    Features.FAST_FORWARD,
    Features.REWIND,
    Features.MEDIA_TITLE,
    Features.MEDIA_ARTIST,
    Features.MEDIA_ALBUM,
    Features.MEDIA_IMAGE_URL,
    Features.MEDIA_POSITION,
    Features.MEDIA_DURATION,
    Features.REPEAT,
    Features.SHUFFLE,
]


def _number(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class VLCMediaPlayer(MediaPlayerEntity):
    """VLC media player entity."""

    def __init__(self, config: VLCConfig, device: VLCDevice):
        self._device = device
        super().__init__(
            f"vlc_{config.identifier}_media_player",
            config.device_name,
            FEATURES,
            {
                Attributes.STATE: States.UNKNOWN,
                Attributes.VOLUME: 0,
                Attributes.MUTED: False,
                Attributes.MEDIA_POSITION: 0,
                Attributes.MEDIA_DURATION: 0,
                Attributes.MEDIA_TITLE: "",
                Attributes.MEDIA_ARTIST: "",
                Attributes.MEDIA_ALBUM: "",
                Attributes.MEDIA_IMAGE_URL: "",
                Attributes.REPEAT: RepeatMode.OFF,
                Attributes.SHUFFLE: False,
            },
            device_class=DeviceClasses.STREAMING_BOX,
            cmd_handler=self._handle_command,
        )
        self.subscribe_to_device(device)

    async def sync_state(self) -> None:
        status = self._device.status
        if self._device.state == "UNAVAILABLE" or status is None:
            self.update({Attributes.STATE: States.UNAVAILABLE})
            return

        vlc_state = status.get("state", "stopped")
        if vlc_state == "playing":
            state = States.PLAYING
        elif vlc_state == "paused":
            state = States.PAUSED
        elif vlc_state == "stopped":
            state = States.OFF
        else:
            state = States.ON

        vlc_volume = _number(status.get("volume", 256), 256)
        meta = (status.get("information") or {}).get("category", {}).get("meta", {})
        if not isinstance(meta, dict):
            meta = {}

        if meta:
            title = str(meta.get("title", meta.get("filename", "")))
            artist = str(meta.get("artist", ""))
            album = str(meta.get("album", ""))
            image_url = self._device.client.get_album_art_url() if title and state != States.OFF else ""
        else:
            title = artist = album = image_url = ""

        if status.get("loop", False):
            repeat = RepeatMode.ALL
        elif status.get("repeat", False):
            repeat = RepeatMode.ONE
        else:
            repeat = RepeatMode.OFF

        self.update(
            {
                Attributes.STATE: state,
                Attributes.VOLUME: int((vlc_volume / 512) * 100),
                Attributes.MUTED: vlc_volume == 0,
                Attributes.MEDIA_POSITION: _number(status.get("time", 0)),
                Attributes.MEDIA_DURATION: _number(status.get("length", 0)),
                Attributes.MEDIA_TITLE: title,
                Attributes.MEDIA_ARTIST: artist,
                Attributes.MEDIA_ALBUM: album,
                Attributes.MEDIA_IMAGE_URL: image_url,
                Attributes.REPEAT: repeat,
                Attributes.SHUFFLE: bool(status.get("random", False)),
            }
        )

    async def _handle_command(self, entity, cmd_id: str, params: Dict[str, Any] = None) -> StatusCodes:
        client = self._device.client
        _LOG.debug("[%s] Command %s %s", self.id, cmd_id, params)

        try:
            if cmd_id == Commands.PLAY_PAUSE:
                success = await client.play_pause_toggle()
            elif cmd_id == Commands.STOP:
                success = await client.stop()
            elif cmd_id == Commands.NEXT:
                success = await client.next_track()
            elif cmd_id == Commands.PREVIOUS:
                success = await client.previous_track()
            elif cmd_id == Commands.VOLUME:
                success = await client.set_volume(_number(params.get("volume", 50), 50) if params else 50)
            elif cmd_id == Commands.VOLUME_UP:
                success = await client.volume_up()
            elif cmd_id == Commands.VOLUME_DOWN:
                success = await client.volume_down()
            elif cmd_id == Commands.MUTE_TOGGLE:
                success = await client.mute_toggle()
            elif cmd_id == Commands.MUTE:
                success = await client.mute()
            elif cmd_id == Commands.UNMUTE:
                success = await client.unmute()
            elif cmd_id == Commands.SEEK:
                success = await client.seek(_number(params.get("media_position", 0)) if params else 0)
            elif cmd_id == Commands.FAST_FORWARD:
                success = await client.seek_relative(30)
            elif cmd_id == Commands.REWIND:
                success = await client.seek_relative(-30)
            elif cmd_id == Commands.REPEAT:
                success = await client.repeat_toggle()
            elif cmd_id == Commands.SHUFFLE:
                success = await client.shuffle_toggle()
            else:
                return StatusCodes.NOT_IMPLEMENTED

            if success:
                await asyncio.sleep(0.5)
                await self._device.refresh()
            return StatusCodes.OK if success else StatusCodes.SERVER_ERROR
        except Exception as err:
            _LOG.error("[%s] Command %s failed: %s", self.id, cmd_id, err)
            return StatusCodes.SERVER_ERROR
