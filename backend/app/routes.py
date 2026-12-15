from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from .chain import chain_mode, chain_write_available
from .config import Settings, get_settings
from .database import get_engine, get_session
from .db import Agent, AuditEvent, Permission, utcnow
from .schemas import (
    AgentCreate,
    AgentRead,
    AuditRead,
    PermissionCreate,
    PermissionRead,
    TaskRequest,
    TaskResponse,
    VerifyResponse,
)
from .services import DomainError, as_utc
from .services.audit import AuditService
from .services.executor import AgentExecutor, TaskExecution
from .services.identity import IdentityService
from .services.permissions import PermissionService

health_router = APIRouter()
api_router = APIRouter()

_identity = IdentityService()
_permissions = PermissionService(_identity)
_audit = AuditService()
_executor = AgentExecutor(_permissions, _audit, _identity)


@health_router.get("/health")
def health() -> dict:
    settings = get_settings()
    get_engine(settings)
    mode = chain_mode(settings)
    return {
        "status": "ok",
        "chain_adapter": settings.chain_adapter,
        "chain_mode": mode,
        "chain_write_available": chain_write_available(settings),
    }


@api_router.get("/status")
def api_status() -> dict:
    settings = get_settings()
    mode = chain_mode(settings)
    return {
        "service": "QuantTrust",
        "api_version": "0.1",
        "chain_mode": mode,
        "chain_write_available": chain_write_available(settings),
    }


def demo_owner(settings: Settings = Depends(get_settings)) -> str:
    """Server-bound demo owner; never sourced from the client/agent."""
    return settings.demo_owner_id


def _to_http(err: DomainError) -> HTTPException:
    return HTTPException(
        status_code=err.status_code,
        detail={"code": err.code, "message": err.message, **err.extra},
    )


def _agent_read(agent: Agent) -> AgentRead:
    return AgentRead(
        id=agent.id,
        owner_id=agent.owner_id,
        name=agent.name,
        description=agent.description,
        version=agent.version,
        capabilities=list(agent.capabilities_json or []),
        status=agent.status,
        created_at=as_utc(agent.created_at),
        chain_agent_id=agent.chain_agent_id,
        chain_tx_hash=agent.chain_tx_hash,
        chain_mode=chain_mode(get_settings()),
    )


def _permission_read(permission: Permission) -> PermissionRead:
    return PermissionRead(
        id=permission.id,
        agent_id=permission.agent_id,
        owner_id=permission.owner_id,
        action=permission.action,
        resource=permission.resource,
        expires_at=as_utc(permission.expires_at),
        revoked_at=as_utc(permission.revoked_at),
        created_at=as_utc(permission.created_at),
        chain_permission_ref=permission.chain_permission_ref,
        chain_tx_hash=permission.chain_tx_hash,
        chain_mode=chain_mode(get_settings()),
    )


@api_router.post("/agents", response_model=AgentRead, status_code=201)
def create_agent(
    req: AgentCreate,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> AgentRead:
    try:
        agent = _identity.register(session, owner_id, req)
    except DomainError as err:
        raise _to_http(err) from err
    return _agent_read(agent)


@api_router.get("/agents", response_model=list[AgentRead])
def list_agents(
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> list[AgentRead]:
    return [_agent_read(agent) for agent in _identity.list(session, owner_id)]


@api_router.get("/agents/{agent_id}", response_model=AgentRead)
def get_agent(
    agent_id: str,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> AgentRead:
    try:
        agent = _identity.get(session, agent_id, owner_id)
    except DomainError as err:
        raise _to_http(err) from err
    return _agent_read(agent)


@api_router.post("/agents/{agent_id}/disable", response_model=AgentRead)
def disable_agent(
    agent_id: str,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> AgentRead:
    try:
        agent = _identity.disable(session, agent_id, owner_id, utcnow())
    except DomainError as err:
        raise _to_http(err) from err
    return _agent_read(agent)


@api_router.post(
    "/agents/{agent_id}/permissions", response_model=PermissionRead, status_code=201
)
def grant_permission(
    agent_id: str,
    req: PermissionCreate,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> PermissionRead:
    try:
        permission = _permissions.grant(
            session, agent_id, owner_id, req.action, req.resource, req.expires_at, utcnow()
        )
    except DomainError as err:
        raise _to_http(err) from err
    return _permission_read(permission)


@api_router.get(
    "/agents/{agent_id}/permissions", response_model=list[PermissionRead]
)
def list_permissions(
    agent_id: str,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> list[PermissionRead]:
    try:
        permissions = _permissions.list_for_agent(session, agent_id, owner_id)
    except DomainError as err:
        raise _to_http(err) from err
    return [_permission_read(permission) for permission in permissions]


@api_router.delete("/permissions/{permission_id}", response_model=PermissionRead)
def revoke_permission(
    permission_id: str,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> PermissionRead:
    try:
        permission = _permissions.revoke(session, permission_id, owner_id, utcnow())
    except DomainError as err:
        raise _to_http(err) from err
    return _permission_read(permission)


def _audit_read(event: AuditEvent, report: dict | None) -> AuditRead:
    return AuditRead(
        id=event.id,
        agent_id=event.agent_id,
        action=event.action,
        resource=event.resource,
        outcome=event.outcome,
        reason=event.reason,
        permission_id=event.permission_id,
        authorization=event.authorization_json,
        report=report,
        report_sha256=event.report_sha256,
        created_at=as_utc(event.created_at),
        chain_status=event.chain_status,
        chain_tx_hash=event.chain_tx_hash,
        chain_event_ref=event.chain_event_ref,
        is_mock=event.chain_status == "mock",
    )


def _task_response(execution: TaskExecution) -> TaskResponse:
    return TaskResponse(
        report=execution.report,
        audit=_audit_read(execution.audit, execution.report),
        chain_status=execution.chain_status,
        is_mock=execution.is_mock,
    )


@api_router.post("/agents/{agent_id}/tasks", response_model=TaskResponse)
def execute_task(
    agent_id: str,
    req: TaskRequest,
    response: Response,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> TaskResponse:
    try:
        execution = _executor.execute_task(session, agent_id, owner_id, req, utcnow())
    except DomainError as err:
        raise _to_http(err) from err
    response.status_code = 200 if execution.replayed else 201
    return _task_response(execution)


@api_router.get("/audit/{audit_id}", response_model=AuditRead)
def get_audit(
    audit_id: str,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> AuditRead:
    try:
        event, report = _audit.get_audit(session, audit_id, owner_id)
    except DomainError as err:
        raise _to_http(err) from err
    return _audit_read(event, report)


@api_router.get("/agents/{agent_id}/audit", response_model=list[AuditRead])
def list_agent_audits(
    agent_id: str,
    limit: int = Query(50, ge=1, le=200),
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> list[AuditRead]:
    try:
        events = _audit.list_for_agent(session, agent_id, owner_id, limit)
    except DomainError as err:
        raise _to_http(err) from err
    # Report bodies are intentionally omitted here; fetch one audit by id to
    # read the full report.
    return [_audit_read(event, None) for event in events]


@api_router.post("/audit/{audit_id}/verify", response_model=VerifyResponse)
def verify_audit(
    audit_id: str,
    session: Session = Depends(get_session),
    owner_id: str = Depends(demo_owner),
) -> VerifyResponse:
    try:
        result = _audit.verify(session, audit_id, owner_id)
    except DomainError as err:
        raise _to_http(err) from err
    return VerifyResponse(**result)
