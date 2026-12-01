"""
VLC integration driver for Unfolded Circle Remote Two/Three.

:copyright: (c) 2025 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

from ucapi_framework import BaseIntegrationDriver

from uc_intg_vlcmedia.config import VLCConfig
from uc_intg_vlcmedia.device import VLCDevice
from uc_intg_vlcmedia.media_player import VLCMediaPlayer

_ENTITY_PREFIX = "vlc_"
_ENTITY_SUFFIX = "_media_player"


class VLCDriver(BaseIntegrationDriver[VLCDevice, VLCConfig]):
    def __init__(self) -> None:
        super().__init__(
            device_class=VLCDevice,
            entity_classes=[VLCMediaPlayer],
            driver_id="uc_intg_vlcmedia",
        )

    def device_from_entity_id(self, entity_id: str) -> str | None:
        if entity_id.startswith(_ENTITY_PREFIX) and entity_id.endswith(_ENTITY_SUFFIX):
            return entity_id[len(_ENTITY_PREFIX) : -len(_ENTITY_SUFFIX)] or None
        return None

    def entity_type_from_entity_id(self, entity_id: str) -> str | None:
        return "media_player"
