from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


AssetId = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")]


class NetworkInput(Model):
    assetId: AssetId
    ssid: str = Field(min_length=1, max_length=120)
    channel: Annotated[int, Field(strict=True, ge=1, le=233)] | None = None
    signalPercent: Annotated[int, Field(strict=True, ge=0, le=100)] | None = None
    signalDbm: Annotated[float, Field(strict=True, ge=-150, le=0)] | None = None
    wifiStandard: str | None = Field(default=None, max_length=40)
    securityProtocol: str | None = Field(default=None, max_length=40)
    cipher: str | None = Field(default=None, max_length=40)
    authentication: str | None = Field(default=None, max_length=40)
    observedAt: datetime
    source: Literal["manual", "synthetic", "detected"]
    note: str = Field(default="", max_length=500)
    passiveAuthorizationId: str | None = None

    @field_validator("passiveAuthorizationId")
    @classmethod
    def nonempty_permission(cls, value):
        if value == "":
            raise ValueError("El identificador del permiso no puede estar vacío.")
        return value

    @field_validator("observedAt")
    @classmethod
    def require_timezone(cls, value):
        if value.utcoffset() is None:
            raise ValueError("observedAt requiere zona horaria")
        return value.astimezone(timezone.utc)

    @field_validator("wifiStandard", "securityProtocol", "cipher", "authentication")
    @classmethod
    def normalize_empty(cls, value):
        return value or None


class Network(Model):
    assetId: AssetId
    ssid: str
    channel: int | None
    signalPercent: int | None
    signalDbm: float | None
    wifiStandard: str | None
    securityProtocol: str | None
    cipher: str | None
    authentication: str | None
    observedAt: datetime
    createdAt: datetime
    source: Literal["manual", "synthetic", "detected"]
    note: str


class AuthorizationInput(Model):
    assetId: AssetId
    confirmed: StrictBool
    actorName: str = Field(min_length=1, max_length=120)
    scope: Literal["passiveDiscovery", "configurationAssessment", "controlledCapture", "controlledCredentialTest"]
    validForMinutes: int = Field(default=60, strict=True, ge=1, le=1440)
    reason: str = Field(default="", max_length=300)

    @field_validator("confirmed")
    @classmethod
    def require_consent(cls, value):
        if not value:
            raise ValueError("Confirma propiedad y permiso para la red.")
        return value


class Authorization(Model):
    id: str
    assetId: AssetId
    actorName: str
    scope: Literal["passiveDiscovery", "configurationAssessment", "controlledCapture", "controlledCredentialTest"]
    grantedAt: str
    expiresAt: str
    revokedAt: str | None
    reason: str = ""


class SuspiciousAlertInput(Model):
    assetId: AssetId
    passiveAuthorizationId: str = Field(min_length=1, max_length=80)
    observedAt: datetime
    level: Literal["review", "suspicious"]
    score: Annotated[int, Field(strict=True, ge=30, le=100)]
    radioRef: str = Field(pattern=r"^radio-[0-9a-f]{12}$")
    indicators: list[str] = Field(min_length=1, max_length=10)
    explanation: str = Field(min_length=1, max_length=500)
    limitations: list[str] = Field(min_length=1, max_length=10)

    @field_validator("observedAt")
    @classmethod
    def require_timezone(cls, value):
        if value.utcoffset() is None:
            raise ValueError("observedAt requiere zona horaria")
        return value.astimezone(timezone.utc)

    @field_validator("indicators")
    @classmethod
    def validate_indicators(cls, value):
        allowed = {
            "unknownRadioForAuthorizedSsid", "securityDowngrade", "securityMismatch",
            "cipherMismatch", "unexpectedChannel", "abruptSignalChange",
        }
        if any(item not in allowed for item in value) or len(value) != len(set(value)):
            raise ValueError("Los indicadores deben pertenecer a la versión vigente y no repetirse.")
        return value


class SuspiciousAlert(Model):
    assetId: AssetId
    observedAt: datetime
    createdAt: datetime
    level: Literal["review", "suspicious"]
    score: int
    radioRef: str
    indicators: list[str]
    explanation: str
    limitations: list[str]


class SuspiciousAlertPage(Model):
    items: list[SuspiciousAlert]
    limit: int
    offset: int


class AuditInput(Model):
    assetId: AssetId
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
    assetId: AssetId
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


class AuthorizationPage(Model):
    items: list[Authorization]
    limit: int
    offset: int


class DictionaryRecord(Model):
    id: str
    name: str
    byteSize: int
    entryCount: int
    sha256: str
    createdAt: str
    removedAt: str | None


class DictionaryPage(Model):
    items: list[DictionaryRecord]
    limit: int
    offset: int


class CredentialTestResultInput(Model):
    status: Literal["completed", "failed", "timedOut", "cancelled"]
    recovered: StrictBool
    attempts: Annotated[int, Field(strict=True, ge=0)]
    entriesTested: Annotated[int, Field(strict=True, ge=0)]
    elapsedMs: Annotated[float, Field(ge=0)]
    secretRef: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    errorCode: str | None = Field(default=None, max_length=80)

    @field_validator("entriesTested")
    @classmethod
    def entries_cover_attempts(cls, value, info):
        if value < info.data.get("attempts", 0):
            raise ValueError("entriesTested no puede ser menor que attempts.")
        return value


class JobInput(Model):
    assetId: AssetId
    authorizationId: str = Field(min_length=1, max_length=80)
    dictionaryId: str = Field(min_length=1, max_length=80)
    captureReferenceId: str = Field(min_length=1, max_length=120)
    operation: Literal["controlledCredentialTest"] = "controlledCredentialTest"
    result: CredentialTestResultInput

    @field_validator("result")
    @classmethod
    def coherent_result(cls, value):
        if value.recovered:
            if value.status != "completed":
                raise ValueError("Solo un trabajo completado puede marcar recovered.")
            if value.secretRef is None:
                raise ValueError("Una recuperación requiere secretRef.")
            if value.errorCode is not None:
                raise ValueError("Una recuperación no lleva errorCode.")
        else:
            if value.secretRef is not None:
                raise ValueError("Sin recuperación no debe haber secretRef.")
            if value.status == "failed" and value.errorCode is None:
                raise ValueError("Un trabajo fallido requiere errorCode.")
            if value.status != "failed" and value.errorCode is not None:
                raise ValueError("Solo un trabajo fallido lleva errorCode.")
        return value


class Job(Model):
    id: str
    assetId: AssetId
    authorizationId: str
    operation: Literal["controlledCredentialTest"]
    dictionaryId: str
    dictionaryRef: str
    captureReferenceId: str
    status: Literal["completed", "failed", "timedOut", "cancelled"]
    recovered: bool
    attempts: int
    entriesTested: int
    elapsedMs: float
    secretRef: str | None
    errorCode: str | None
    createdAt: str


class JobPage(Model):
    items: list[Job]
    limit: int
    offset: int


class ErrorDetail(Model):
    code: str
    message: str
    fields: list[str] | None = None


class ErrorResponse(Model):
    error: ErrorDetail
