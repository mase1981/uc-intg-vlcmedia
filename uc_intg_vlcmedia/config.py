"""
Configuration for the VLC integration.

:copyright: (c) 2025 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

import json
import logging
import os
from dataclasses import dataclass
from typing import Any

from ucapi_framework import BaseConfigManager

_LOG = logging.getLogger(__name__)


@dataclass
class VLCConfig:
    identifier: str = ""
    device_name: str = ""
    host: str = ""
    port: int = 8080
    password: str = ""


class VLCConfigManager(BaseConfigManager[VLCConfig]):
    """Reads and writes the original config.json layout: {"devices": {id: {host, port, password, device_name}}}."""

    _extra: dict[str, Any] = {}

    def load(self) -> bool:
        if not os.path.exists(self._cfg_file_path):
            return False
        try:
            with open(self._cfg_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as err:
            _LOG.error("Cannot read config file %s: %s", self._cfg_file_path, err)
            return False

        self._config.clear()
        if isinstance(data, dict):
            self._extra = {k: v for k, v in data.items() if k != "devices"}
            devices = data.get("devices")
            for device_id, entry in devices.items() if isinstance(devices, dict) else []:
                if not isinstance(entry, dict) or not entry.get("host"):
                    _LOG.warning("Skipping invalid device entry %s", device_id)
                    continue
                try:
                    port = int(entry.get("port", 8080))
                except (TypeError, ValueError):
                    port = 8080
                self._config.append(
                    VLCConfig(
                        identifier=str(device_id),
                        device_name=str(entry.get("device_name") or f"VLC {entry['host']}"),
                        host=str(entry["host"]),
                        port=port,
                        password=str(entry.get("password", "")),
                    )
                )
        elif isinstance(data, list):
            for item in data:
                device = self.deserialize_device(item) if isinstance(item, dict) else None
                if device:
                    self._config.append(device)
        _LOG.info("Loaded %d device(s) from configuration", len(self._config))
        return True

    def store(self) -> bool:
        data = dict(self._extra)
        data["devices"] = {
            item.identifier: {
                "host": item.host,
                "port": item.port,
                "password": item.password,
                "device_name": item.device_name,
            }
            for item in self._config
        }
        tmp_path = f"{self._cfg_file_path}.tmp"
        try:
            os.makedirs(self._data_path, exist_ok=True)
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self._cfg_file_path)
            return True
        except OSError as err:
            _LOG.error("Cannot write the config file: %s", err)
            return False
