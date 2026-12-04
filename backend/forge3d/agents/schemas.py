from __future__ import annotations

from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


CommandName = Literal[
    "create_primitive",
    "update_transform",
    "set_component_lock",
    "add_modifier",
    "delete_component",
]


class AgentCommand(BaseModel):
    """Canonical, provider-independent command envelope for one safe operation."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: CommandName
    arguments: dict[str, Any] = Field(default_factory=dict)


class PlanRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)


class AgentPlan(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    summary: str
    assumptions: list[str] = Field(default_factory=list)
    commands: list[AgentCommand] = Field(min_length=1, max_length=128)


class AgentRunRequest(BaseModel):
    prompt: str | None = Field(default=None, min_length=3, max_length=2000)
    plan: AgentPlan | None = None

    def resolved_plan_input(self) -> bool:
        return self.plan is not None

