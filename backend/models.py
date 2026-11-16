from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NetworkInput(Model):
    name: str = Field(min_length=1, max_length=120)
    channel: Annotated[int, Field(strict=True, ge=1, le=233)] | None = None
    signalDbm: Annotated[float, Field(strict=True, ge=-150, le=0)] | None = None
    protocol: str | None = Field(default=None, max_length=40)
    cipher: str | None = Field(default=None, max_length=40)
    authentication: str | None = Field(default=None, max_length=40)
    source: Literal["manual", "synthetic"]
    note: str = Field(default="", max_length=500)

    @field_validator("protocol", "cipher", "authentication")
    @classmethod
    def normalize_empty(cls, value):
        return value or None


class Network(NetworkInput):
    id: str
    createdAt: str


class AuthorizationInput(Model):
    confirmed: StrictBool
    actorName: str = Field(min_length=1, max_length=120)
    scope: Literal["configurationAssessment"] = "configurationAssessment"
    validForMinutes: int = Field(default=60, strict=True, ge=1, le=1440)

    @field_validator("confirmed")
    @classmethod
    def require_consent(cls, value):
        if not value:
            raise ValueError("Confirma propiedad y permiso para la red.")
        return value


class Authorization(Model):
    id: str
    networkId: str
    actorName: str
    scope: Literal["configurationAssessment"]
    grantedAt: str
    expiresAt: str
    revokedAt: str | None


class AuditInput(Model):
    networkId: str = Field(min_length=1, max_length=80)
    authorizationId: str = Field(min_length=1, max_length=80)
    operation: Literal["configurationAssessment"] = "configurationAssessment"


class Evaluation(Model):
    level: Literal["highRisk", "review", "unknown", "notApplicable"]
    explanation: str
    ruleId: str
    rulesVersion: str
    recommendations: list[str]
    limitations: list[str]


class Audit(Model):
    id: str
    networkId: str
    authorizationId: str
    operation: Literal["configurationAssessment"]
    status: Literal["completed"]
    startedAt: str
    finishedAt: str
    durationMs: float
    networkSnapshot: Network
    result: Evaluation


class NetworkPage(Model):
    items: list[Network]
    limit: int
    offset: int


class AuditPage(Model):
    items: list[Audit]
    limit: int
    offset: int


class ErrorDetail(Model):
    code: str
    message: str
    fields: list[str] | None = None


class ErrorResponse(Model):
    error: ErrorDetail
