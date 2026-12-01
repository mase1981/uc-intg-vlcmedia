"""
Setup flow for the VLC integration.

:copyright: (c) 2025 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

import hashlib
import logging
from typing import Any

from ucapi import RequestUserInput
from ucapi_framework import BaseSetupFlow

from uc_intg_vlcmedia.client import VLCClient
from uc_intg_vlcmedia.config import VLCConfig

_LOG = logging.getLogger(__name__)


class VLCSetupFlow(BaseSetupFlow[VLCConfig]):
    def get_manual_entry_form(self, error: str = "") -> RequestUserInput:
        settings: list[dict[str, Any]] = []
        if error:
            settings.append(
                {"id": "error", "label": {"en": ""}, "field": {"label": {"value": {"en": f"Error: {error}"}}}}
            )
        settings += [
            {
                "id": "host",
                "label": {"en": "VLC Player IP Address"},
                "field": {"text": {"value": ""}},
            },
            {
                "id": "port",
                "label": {"en": "HTTP Port"},
                "field": {"number": {"value": 8080, "min": 1, "max": 65535}},
            },
            {
                "id": "password",
                "label": {"en": "Password"},
                "field": {"password": {"value": ""}},
            },
            {
                "id": "device_name",
                "label": {"en": "Device Name"},
                "field": {"text": {"value": ""}},
            },
        ]
        return RequestUserInput({"en": "VLC Player Setup"}, settings)

    async def query_device(self, input_values: dict[str, Any]) -> VLCConfig | RequestUserInput:
        host = str(input_values.get("host", "")).strip()
        password = str(input_values.get("password", "")).strip()
        device_name = str(input_values.get("device_name", "")).strip()
        try:
            port = int(float(input_values.get("port", 8080)))
        except (TypeError, ValueError):
            return self.get_manual_entry_form("Port must be a number.")

        if not host or not password or not device_name:
            return self.get_manual_entry_form("IP address, password and device name are required.")
        if not 1 <= port <= 65535:
            return self.get_manual_entry_form("Port must be between 1 and 65535.")

        client = VLCClient(host, port, password)
        try:
            reachable = await client.connect()
        finally:
            await client.disconnect()
        if not reachable:
            return self.get_manual_entry_form(
                f"Cannot connect to VLC at {host}:{port}. Check the address, port, password and that the web interface is enabled."
            )

        identifier = hashlib.md5(f"{host}:{port}".encode()).hexdigest()[:8]
        return VLCConfig(identifier=identifier, device_name=device_name, host=host, port=port, password=password)
