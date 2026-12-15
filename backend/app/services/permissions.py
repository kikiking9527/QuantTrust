"""Scoped permission service with deny-by-default authorization.

Authorization is server-authoritative: :meth:`PermissionService.evaluate`
returns an explicit ``allowed`` flag plus a ``reason``, and every protected
operation re-checks owner, agent status and scope. Chain anchoring is out of
scope in this phase; all ``chain_*`` fields remain ``None`` and responses are
labelled by the configured chain mode (``mock``, ``live`` or ``disabled``).
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import Agent, Permission
from . import ConflictError, NotFoundError, UnprocessableError, as_utc
from .identity import IdentityService


class PermissionService:
    def __init__(self, identity: IdentityService) -> None:
        self._identity = identity

    def grant(
        self,
        session: Session,
        agent_id: str,
        owner_id: str,
        action: str,
        resource: str,
        expires_at: datetime | None,
        now: datetime,
    ) -> Permission:
        now = as_utc(now)
        agent = self._identity.get(session, agent_id, owner_id)
        if agent.status != "active":
            raise ConflictError("agent_inactive", "Agent is not active.")

        expiry = as_utc(expires_at)
        if expiry is not None and expiry <= now:
            raise UnprocessableError(
                "invalid_expires_at", "expires_at must be in the future."
            )

        # Revoke any unrevoked, already-expired permissions in the same scope so
        # the active-scope partial unique index does not block a re-grant.
        stale = session.scalars(
            select(Permission).where(
                Permission.agent_id == agent_id,
                Permission.action == action,
                Permission.resource == resource,
                Permission.revoked_at.is_(None),
            )
        ).all()
        for perm in stale:
            if perm.expires_at is not None and as_utc(perm.expires_at) <= now:
                perm.revoked_at = now
        session.flush()  # persist revokes before the insert below

        permission = Permission(
            agent_id=agent_id,
            owner_id=owner_id,
            action=action,
            resource=resource,
            expires_at=expiry,
        )
        session.add(permission)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise ConflictError(
                "duplicate_permission",
                "An active permission for this action/resource already exists.",
            ) from None
        session.refresh(permission)
        return permission

    def list_for_agent(
        self, session: Session, agent_id: str, owner_id: str
    ) -> list[Permission]:
        self._identity.get(session, agent_id, owner_id)
        permissions = session.scalars(
            select(Permission)
            .where(Permission.agent_id == agent_id, Permission.owner_id == owner_id)
            .order_by(Permission.created_at, Permission.id)
        ).all()
        return list(permissions)

    def revoke(
        self, session: Session, permission_id: str, owner_id: str, now: datetime
    ) -> Permission:
        now = as_utc(now)
        permission = session.get(Permission, permission_id)
        if permission is None or permission.owner_id != owner_id:
            raise NotFoundError("permission_not_found", "Permission not found.")
        if permission.revoked_at is None:
            permission.revoked_at = now
            session.commit()
            session.refresh(permission)
        return permission

    def evaluate(
        self,
        session: Session,
        agent_id: str,
        owner_id: str,
        action: str,
        resource: str,
        now: datetime,
    ) -> dict:
        """Authorize an action on a resource for an agent.

        Decision order (each denial short-circuits):
        1. agent_not_found (missing OR foreign-owned, no existence leak) ->
        2. agent_inactive -> 3. permission_missing -> 4. scope_mismatch ->
        5. permission_revoked -> 6. permission_expired -> 7. authorized.
        """
        now = as_utc(now)
        agent = session.get(Agent, agent_id)
        if agent is None or agent.owner_id != owner_id:
            return {"allowed": False, "permission_id": None, "reason": "agent_not_found"}
        if agent.status != "active":
            return {"allowed": False, "permission_id": None, "reason": "agent_inactive"}

        permissions = session.scalars(
            select(Permission)
            .where(Permission.agent_id == agent_id)
            .order_by(Permission.created_at.desc())
        ).all()
        if not permissions:
            return {"allowed": False, "permission_id": None, "reason": "permission_missing"}

        matched = [
            perm
            for perm in permissions
            if perm.action == action and perm.resource == resource
        ]
        if not matched:
            return {"allowed": False, "permission_id": None, "reason": "scope_mismatch"}

        active: Permission | None = None
        revoked: Permission | None = None
        expired: Permission | None = None
        for perm in matched:
            if perm.revoked_at is not None:
                revoked = revoked or perm
                continue
            perm_expiry = as_utc(perm.expires_at)
            if perm_expiry is not None and perm_expiry <= now:
                expired = expired or perm
                continue
            active = active or perm

        if active is not None:
            return {"allowed": True, "permission_id": active.id, "reason": "authorized"}
        if revoked is not None:
            return {
                "allowed": False,
                "permission_id": revoked.id,
                "reason": "permission_revoked",
            }
        if expired is not None:
            return {
                "allowed": False,
                "permission_id": expired.id,
                "reason": "permission_expired",
            }
        # Unreachable given the matched set is non-empty; kept for clarity.
        return {"allowed": False, "permission_id": None, "reason": "scope_mismatch"}
