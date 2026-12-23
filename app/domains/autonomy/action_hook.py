from __future__ import annotations

from .controller import AutonomyController

ACTION_PIPELINE_STAGE = "BEFORE_AUTHORIZE"


def assert_pre_authorize_boundary(controller: AutonomyController) -> None:
    if controller.STAGE != ACTION_PIPELINE_STAGE:
        raise RuntimeError("Autonomy Controller must run before AUTHORIZE")
