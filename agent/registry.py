"""Central registry for all MaaWC4 custom recognitions and actions.

Keeping one registry lets both:
1. Standalone AgentServer (for MFAAvalonia / MaaPiCli / PI v2 GUIs)
2. Local CLI Runner (Resource.register_custom_*)
load the exact same set of custom modules.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from maa.custom_action import CustomAction
from maa.custom_recognition import CustomRecognition

from agent.custom.actions import CameraControlAction, TacticalStepAction
from agent.custom.box_export import CaptureTopBarResourcesAction, ExportAccountBoxAction
from agent.custom.cuba_stats import CubaStatsReportAction
from agent.custom.elite_export import ExportEliteForcesAction
from agent.custom.general_details_scan import (
    ExportGeneralDetailsAction,
    ScanOwnedGeneralDetailsAction,
)
from agent.custom.generals_export import ExportOwnedGeneralsAction
from agent.custom.recognizers import (
    BattleHudRecognizer,
    GeneralDetailRecognizer,
    UnitMarkerRecognizer,
)

if TYPE_CHECKING:
    from maa.resource import Resource

CUSTOM_RECOGNITIONS: dict[str, type[CustomRecognition]] = {
    "WC4_BattleHudRecognizer": BattleHudRecognizer,
    "WC4_UnitMarkerRecognizer": UnitMarkerRecognizer,
    "WC4_GeneralDetailRecognizer": GeneralDetailRecognizer,
}

CUSTOM_ACTIONS: dict[str, type[CustomAction]] = {
    "WC4_CameraControlAction": CameraControlAction,
    "WC4_TacticalStepAction": TacticalStepAction,
    "WC4_ExportOwnedGenerals": ExportOwnedGeneralsAction,
    "WC4_ExportGeneralDetails": ExportGeneralDetailsAction,
    "WC4_ScanOwnedGeneralDetails": ScanOwnedGeneralDetailsAction,
    "WC4_ExportEliteForces": ExportEliteForcesAction,
    "WC4_CaptureTopBarResources": CaptureTopBarResourcesAction,
    "WC4_ExportAccountBox": ExportAccountBoxAction,
    "WC4_CubaStatsReport": CubaStatsReportAction,
}


def register_to_agent_server() -> None:
    """Register all custom handlers onto MaaFramework AgentServer.

    Note: `maa.agent.agent_server` switches the process-wide Library into
    AgentServer mode on import, so it must be imported lazily here only.
    """
    from maa.agent.agent_server import AgentServer

    for name, cls in CUSTOM_RECOGNITIONS.items():
        AgentServer.register_custom_recognition(name, cls())
    for name, cls in CUSTOM_ACTIONS.items():
        AgentServer.register_custom_action(name, cls())


def register_to_resource(resource: Resource) -> None:
    """Register all custom handlers onto an in-process Resource instance."""
    for name, cls in CUSTOM_RECOGNITIONS.items():
        if not resource.register_custom_recognition(name, cls()):
            raise RuntimeError(f"Failed to register custom recognition: {name}")
    for name, cls in CUSTOM_ACTIONS.items():
        if not resource.register_custom_action(name, cls()):
            raise RuntimeError(f"Failed to register custom action: {name}")
