from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, ClassVar

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class ModelRegistryRecord(Base):
    __tablename__='model_registry';__table_args__:ClassVar[dict[str,str]]={'schema':'compute'}
    model_id:Mapped[str]=mapped_column(String(128),primary_key=True);provider:Mapped[str]=mapped_column(String(128));version:Mapped[str]=mapped_column(String(128));capabilities:Mapped[list[str]]=mapped_column(JSON,default=list);modalities:Mapped[list[str]]=mapped_column(JSON,default=list);context_limit:Mapped[int]=mapped_column(Integer);cost_profile_json:Mapped[dict[str,Any]]=mapped_column(JSON,default=dict);latency_profile_json:Mapped[dict[str,Any]]=mapped_column(JSON,default=dict);quality_profile_json:Mapped[dict[str,Any]]=mapped_column(JSON,default=dict);reliability:Mapped[float]=mapped_column(Float);privacy_profile:Mapped[str]=mapped_column(String(64));availability:Mapped[bool]=mapped_column(Boolean,default=True);supported_tasks:Mapped[list[str]]=mapped_column(JSON,default=list)
class ComputeRouteRecord(Base):
    __tablename__='compute_routes';__table_args__:ClassVar[dict[str,str]]={'schema':'compute'}
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4);name:Mapped[str]=mapped_column(String(32),unique=True);description:Mapped[str]=mapped_column(Text);model_refs:Mapped[list[str]]=mapped_column(JSON,default=list);verification_required:Mapped[bool]=mapped_column(Boolean,default=False)
class ComputeRunRecord(Base):
    __tablename__='compute_runs';__table_args__:ClassVar[dict[str,str]]={'schema':'compute'}
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4);task_type:Mapped[str]=mapped_column(String(128));route_used:Mapped[str]=mapped_column(String(32));model_used:Mapped[str|None]=mapped_column(String(128));cost:Mapped[float]=mapped_column(Float,default=0);latency_ms:Mapped[int]=mapped_column(Integer,default=0);quality_score:Mapped[float]=mapped_column(Float,default=0);successful:Mapped[bool]=mapped_column(Boolean,default=False);error_cost_estimate:Mapped[float]=mapped_column(Float,default=0);resource_usage_json:Mapped[dict[str,Any]]=mapped_column(JSON,default=dict);downstream_impact:Mapped[float]=mapped_column(Float,default=0);created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
class RoutingThresholdRecord(Base):
    __tablename__='routing_thresholds';__table_args__:ClassVar[dict[str,str]]={'schema':'compute'}
    task_type:Mapped[str]=mapped_column(String(128),primary_key=True);threshold_name:Mapped[str]=mapped_column(String(128),primary_key=True);value:Mapped[float]=mapped_column(Float);learned_from_experiment_id:Mapped[uuid.UUID|None]=mapped_column(UUID(as_uuid=True));updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
class SemanticCacheEntryRecord(Base):
    __tablename__='semantic_cache_entries';__table_args__:ClassVar[dict[str,str]]={'schema':'compute'}
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4);cache_key:Mapped[str]=mapped_column(String(64),unique=True);response_json:Mapped[dict[str,Any]]=mapped_column(JSON);lineage_version:Mapped[str]=mapped_column(String(128));ttl_seconds:Mapped[int]=mapped_column(Integer);hit_count:Mapped[int]=mapped_column(Integer,default=0);created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
class ComputeBudgetRecord(Base):
    __tablename__='compute_budget';__table_args__:ClassVar[dict[str,str]]={'schema':'compute'}
    scope:Mapped[str]=mapped_column(String(128),primary_key=True);period:Mapped[str]=mapped_column(String(64),primary_key=True);used:Mapped[float]=mapped_column(Float,default=0);limit:Mapped[float]=mapped_column(Float)
class ComputeExperimentRecord(Base):
    __tablename__='compute_experiments';__table_args__:ClassVar[dict[str,str]]={'schema':'compute'}
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4);candidate_json:Mapped[dict[str,Any]]=mapped_column(JSON);baseline_metrics_json:Mapped[dict[str,Any]]=mapped_column(JSON);candidate_metrics_json:Mapped[dict[str,Any]]=mapped_column(JSON);validator_ref:Mapped[str|None]=mapped_column(String(128));state:Mapped[str]=mapped_column(String(32),default='draft');created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
