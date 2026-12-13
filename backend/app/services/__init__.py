"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.batch import BatchService
from app.services.bed import BedService
from app.services.tray import TrayService
from app.services.sowing import SowingService
from app.services.irrigation import IrrigationService
from app.services.fert import FertService
from app.services.climate import ClimateService
from app.services.alarm import AlarmService
from app.services.patrol import PatrolService
from app.services.disease import DiseaseService
from app.services.graft import GraftService
from app.services.transplant import TransplantService
from app.services.harden import HardenService
from app.services.sample import SampleService
from app.services.grade import GradeService
from app.services.pack import PackService
from app.services.ship import ShipService
from app.services.duty import DutyService
from app.services.plan import PlanService
from app.services.trace import TraceService

SERVICES: dict[str, BaseModuleService] = {
    "batch": BatchService(),
    "bed": BedService(),
    "tray": TrayService(),
    "sowing": SowingService(),
    "irrigation": IrrigationService(),
    "fert": FertService(),
    "climate": ClimateService(),
    "alarm": AlarmService(),
    "patrol": PatrolService(),
    "disease": DiseaseService(),
    "graft": GraftService(),
    "transplant": TransplantService(),
    "harden": HardenService(),
    "sample": SampleService(),
    "grade": GradeService(),
    "pack": PackService(),
    "ship": ShipService(),
    "duty": DutyService(),
    "plan": PlanService(),
    "trace": TraceService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
