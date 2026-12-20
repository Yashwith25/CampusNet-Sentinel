"""Lab environment schema: the single source of truth for what is safe to test."""
from typing import Literal

from pydantic import IPvAnyAddress, IPvAnyNetwork, Field, model_validator

from app.schemas.policy import Role, StrictModel


class LabTarget(StrictModel):
    target_id: str = Field(min_length=1)
    address: IPvAnyAddress
    destination_class: str = Field(min_length=1)
    description: str = ""


class LabAccount(StrictModel):
    subject_id: str = Field(min_length=1)
    role: Role


class Environment(StrictModel):
    schema_version: Literal["1.1"]
    kind: Literal["Environment"]
    environment_id: str = Field(min_length=1)
    lab_subnets: list[IPvAnyNetwork] = Field(min_length=1)
    targets: list[LabTarget] = Field(min_length=1)
    accounts: list[LabAccount] = Field(min_length=1)

    @model_validator(mode="after")
    def _safe(self):
        for net in self.lab_subnets:
            if not net.is_private:
                raise ValueError(f"lab subnet {net} is not a private range")
        ids = [t.target_id for t in self.targets]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate target_id")
        for t in self.targets:
            if not any(t.address in net for net in self.lab_subnets):
                raise ValueError(f"target {t.target_id} ({t.address}) is outside the lab subnets")
        subj = [a.subject_id for a in self.accounts]
        if len(set(subj)) != len(subj):
            raise ValueError("duplicate subject_id")
        return self

    def target(self, target_id: str) -> LabTarget | None:
        return next((t for t in self.targets if t.target_id == target_id), None)

    def account(self, subject_id: str) -> LabAccount | None:
        return next((a for a in self.accounts if a.subject_id == subject_id), None)
