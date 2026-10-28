"""Pydantic models for Stage B: bootstrap selection and logical groupings."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator

KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CAPABILITY_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)*$")


class BootstrapSelection(BaseModel):
    """The B0 call's reply: rule ids needed for initial setup and scaffolding."""

    ruleIds: list[str] = Field(default_factory=list)
    rationale: str = ""


class PartitionCheck(BaseModel):
    ok: bool
    violations: list[str] = Field(default_factory=list)
    attempts: int = 0
    fallbackApplied: bool = False


class Grouping(BaseModel):
    """One logical set of rules; the bootstrap group is always first and flagged."""

    name: str
    slug: str
    rationale: str = ""
    capability: str
    ruleIds: list[str]
    bootstrap: bool = False

    @field_validator("slug")
    @classmethod
    def _slug_is_kebab(cls, value: str) -> str:
        if not KEBAB_RE.match(value):
            raise ValueError(f"slug must be kebab-case, got: {value!r}")
        return value

    @field_validator("capability")
    @classmethod
    def _capability_is_path(cls, value: str) -> str:
        if not CAPABILITY_RE.match(value):
            raise ValueError(f"capability must be a kebab path like 'pricing/discounts', got: {value!r}")
        return value


class GroupingsChunk(BaseModel):
    """One grouping call's reply (over a chunk of rule cards)."""

    groups: list[Grouping] = Field(default_factory=list)


class GroupingsFile(BaseModel):
    """``analysis/GROUPINGS.json`` — Stage B's whole output, bootstrap group first."""

    groups: list[Grouping] = Field(default_factory=list)
    verification: PartitionCheck | None = None

    @property
    def bootstrap(self) -> Grouping | None:
        for group in self.groups:
            if group.bootstrap:
                return group
        return None

    @property
    def capability_groups(self) -> list[Grouping]:
        return [g for g in self.groups if not g.bootstrap]
