# QuantTrust — Smart Contract Design

## 1. Important prerequisite
Do not code against guessed ME Network parameters. First confirm from official ME documentation:
- EVM compatibility and supported Solidity/compiler versions.
- RPC endpoint and chain ID.
- Testnet/mainnet availability and faucet process.
- Gas token and deployment requirements.
- Explorer URL and transaction lookup.
- Wallet/ME ID identity model.
- Any required registration or ecosystem contract interfaces.

Record verified findings and source URLs in `docs/ME_NETWORK_NOTES.md`.

## 2. MVP contract approach
Prefer one small contract if that reduces deployment and integration risk. Split into multiple contracts only if the verified ME developer conventions or testability justify it.

Suggested logical responsibilities:
- Agent registry: register, update limited metadata, deactivate.
- Permission registry: owner grants/revokes scoped permissions.
- Audit anchor: emit events containing audit ID and output digest.

## 3. Data minimization
Do not store full descriptions, prompts, reports, personal information, or private data on-chain. Store compact identifiers and hashes. Emit events for audit history where practical.

## 4. Suggested interfaces (conceptual, not final ABI)

```solidity
interface IQuantTrust {
    function registerAgent(bytes32 agentId, bytes32 metadataHash) external;
    function deactivateAgent(bytes32 agentId) external;

    function grantPermission(
        bytes32 permissionId,
        bytes32 agentId,
        bytes32 actionHash,
        bytes32 resourceHash,
        uint64 expiresAt
    ) external;

    function revokePermission(bytes32 permissionId) external;

    function anchorAudit(
        bytes32 auditId,
        bytes32 agentId,
        bytes32 outputDigest,
        uint64 timestamp
    ) external;
}
```

This is a design sketch only. The final contract must define ownership, access control, duplicate prevention, event semantics, and replay protection.

## 5. Access-control requirements
- The registering owner controls the agent record.
- Only the permission owner can grant/revoke permissions for that agent.
- An agent cannot grant permissions to itself.
- Only an authorized audit writer can anchor events.
- Prevent duplicate IDs or define deterministic idempotent behavior.
- Use checks-effects-interactions where external calls exist; ideally avoid external calls entirely in the MVP.
- Use a well-reviewed access-control library if supported and appropriate; otherwise keep custom access control minimal and thoroughly tested.

## 6. Tests required
- Owner can register an agent.
- Non-owner cannot modify/deactivate it.
- Owner can grant and revoke permission.
- Non-owner cannot grant/revoke.
- Duplicate agent/permission/audit identifiers are handled safely.
- Unauthorized audit writer cannot anchor records.
- Expiry boundary behavior is tested.
- Events contain the expected IDs and hashes.

## 7. Important limitation
A contract event proves that a particular address submitted a particular commitment to the chain. It does not prove that the AI actually performed the claimed work, that the report is correct, or that the submitter is the real-world person/organization it claims to be. Describe this accurately in the product and demo.
