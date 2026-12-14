"""Agent identity service.

The owner is injected by the caller (the routing layer) and never read from
client input. The backend is authoritative: an agent cannot register itself,
grant itself permissions, or alter its own owner.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import Agent
from ..schemas import AgentCreate
from . import ConflictError, NotFoundError


class IdentityService:
    """Create, list, read and disable agent identities."""

    def register(self, session: Session, owner_id: str, req: AgentCreate) -> Agent:
        existing = session.scalar(
            select(Agent).where(Agent.owner_id == owner_id, Agent.name == req.name)
        )
        if existing is not None:
            raise ConflictError(
                "duplicate_agent",
                f"An agent named '{req.name}' already exists for this owner.",
            )
        agent = Agent(
            owner_id=owner_id,
            name=req.name,
            description=req.description,
            version=req.version,
            capabilities_json=list(req.capabilities),
            status="active",
        )
        session.add(agent)
        session.commit()
        session.refresh(agent)
        return agent

    def list(self, session: Session, owner_id: str) -> list[Agent]:
        agents = session.scalars(
            select(Agent)
            .where(Agent.owner_id == owner_id)
            .order_by(Agent.created_at, Agent.id)
        ).all()
        return list(agents)

    def get(self, session: Session, agent_id: str, owner_id: str) -> Agent:
        agent = session.get(Agent, agent_id)
        if agent is None or agent.owner_id != owner_id:
            raise NotFoundError("agent_not_found", "Agent not found.")
        return agent

    def disable(
        self, session: Session, agent_id: str, owner_id: str, now: datetime
    ) -> Agent:
        # ``now`` is reserved for audit anchoring (Phase 3); disable is
        # owner-only and idempotent.
        agent = self.get(session, agent_id, owner_id)
        if agent.status != "disabled":
            agent.status = "disabled"
            session.commit()
            session.refresh(agent)
        return agent
