# QuantTrust — Product Requirements Document

## 1. Summary
QuantTrust is a developer-oriented trust layer for AI agents. It gives each registered agent a verifiable identity, lets an owner grant and revoke narrowly scoped permissions, and creates tamper-evident audit evidence for important agent actions.

**Primary user:** a developer or operator deploying an AI agent that accesses data or performs actions on behalf of a user.

**Hackathon demo use case:** a research agent analyzes a public market instrument (for example, QQQ), checks authorization before running, produces a report, and anchors the report digest plus minimal audit metadata on ME Network.

## 2. Problem
AI agents increasingly call tools and access external services, but users and developers need clear answers to:
- Which agent performed this action?
- Who controls that agent?
- What was it allowed to do?
- Was permission still active at execution time?
- Has the recorded output changed since it was committed?

QuantTrust provides a verifiable record and an enforceable application-level permission gate. It does not claim to prove that an AI output is correct or that a registered identity is a legally verified person.

## 3. Product principles
- Deny by default.
- Least privilege: permissions are scoped to an action and resource.
- Explicit owner consent.
- Revocation must take effect in the backend immediately and be reflected on-chain according to the selected design.
- Privacy by design: full prompts, private data, and full reports stay off-chain.
- Honest evidence: distinguish on-chain records from local/mock records.
- Small, demonstrable end-to-end workflow over broad feature count.

## 4. MVP scope (P0)
### 4.1 Agent identity
- Owner registers an agent with name, description, version, and declared capabilities.
- System assigns an Agent ID.
- Agent has `Active` or `Revoked/Disabled` status.
- Anyone can view public metadata and the on-chain registration reference, if deployed.
- Only the owner or explicitly authorized administrator can update or disable the agent.

### 4.2 Permission management
- Owner grants an agent permission for a specific action/resource pair.
- Permission includes optional expiry.
- Owner can revoke permission.
- Backend checks permission before every protected action.
- Denials return a clear reason, such as missing, expired, revoked, inactive agent, or scope mismatch.
- Agent cannot grant, broaden, or revoke its own permissions.

### 4.3 Audit trail
- Record agent ID, action, resource identifier, timestamp, outcome, permission reference, and digest of the output.
- Store detailed payload/report off-chain.
- Anchor digest and minimal event metadata on ME Network.
- Provide a verification screen/API that recomputes the digest and checks the chain record.
- Display transaction hash and explorer link only after a real successful transaction.

### 4.4 Demo agent
- A deterministic research demo is acceptable for reliability; an LLM can be optional.
- Example: `analyze_public_market_snapshot` on `QQQ`.
- The agent must request authorization from the backend before running.
- A successful run creates a report and audit record.
- Revoking permission and retrying must fail.

## 5. P1 (only after P0 works)
- Wallet connection and owner identity binding, if supported cleanly by ME Network.
- LLM-backed report generation behind a provider interface.
- Agent capability discovery page.
- Exportable verification receipt.

## 6. Explicitly out of scope
- Automated trading or custody of user funds.
- Agent marketplace, token, DAO, reputation scoring.
- Multi-agent orchestration.
- General-purpose identity claims or KYC.
- Storing prompts, private user data, or complete reports on-chain.
- Claims that a hash proves authorship, truth, or copyright ownership.

## 7. Core user journey
1. User opens QuantTrust dashboard.
2. User registers `Quant Research Agent`.
3. User grants `market:read` and `report:create` for resource `QQQ`.
4. User runs the demo agent.
5. Backend checks agent status and permission scope.
6. Agent produces a report.
7. Backend canonicalizes report JSON and computes SHA-256.
8. Audit service anchors digest and minimal metadata on ME Network.
9. UI shows report, digest, transaction status, and verification result.
10. User revokes `report:create`.
11. User retries; backend denies execution and records a denial event.

## 8. Acceptance criteria
- Agent registration returns a stable ID.
- Unauthorized agent action is denied server-side.
- Expired/revoked permission is denied.
- Scope mismatch is denied.
- Owner-only operations reject other callers.
- Audit digest is reproducible from the stored report.
- On-chain transaction is independently viewable on the correct ME Network explorer, once network details are confirmed.
- UI clearly differentiates pending, failed, confirmed, and mock states.
- Demo can be completed in under five minutes.

## 9. Success metrics for the hackathon demo
- One complete successful authorized run.
- One complete denied run after revocation.
- One independently verifiable on-chain audit anchor.
- Automated tests for positive and negative permission cases.
- Clear English README and 3–5 minute demo script.
