"""Public execution metadata for protocol 0.3 nodes."""
import json
from typing import TypedDict

from .guest import host, types


class ExecutionMetadata(TypedDict):
    adminUiUrl: str | None
    manual: bool
    timezone: str


def execution_metadata(origin: types.Source) -> ExecutionMetadata:
    data = json.loads(host.render("$execution", origin))
    if (not isinstance(data, dict) or not isinstance(data.get("manual"), bool)
            or not isinstance(data.get("timezone"), str) or "adminUiUrl" not in data
            or not isinstance(data["adminUiUrl"], str | None)):
        raise ValueError("Invalid execution metadata")
    return data
