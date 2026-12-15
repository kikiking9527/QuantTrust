// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/// @title QuantTrust Audit Anchor
/// @notice Anchors a SHA-256 digest of an AI agent's output together with
///         minimal audit metadata (agent ID + timestamp).
/// @dev    Stores only compact identifiers and a digest. The full report and
///         any personal data are never stored or emitted. Exact duplicate
///         anchors are idempotent (no-op); conflicting data for the same audit
///         ID reverts. Only the authorized writer may anchor.
contract QuantTrustAuditAnchor {
    struct AuditRecord {
        bytes32 agentId;
        bytes32 outputDigest;
        uint64 timestamp;
    }

    /// @notice Whether an audit ID has already been anchored.
    mapping(bytes32 => bool) public auditExists;
    /// @notice The anchored record for each audit ID.
    mapping(bytes32 => AuditRecord) public audits;

    address public owner;
    address public writer;

    event AuditAnchored(
        bytes32 indexed auditId,
        bytes32 agentId,
        bytes32 outputDigest,
        uint64 timestamp
    );
    event WriterUpdated(address indexed previous, address indexed next);

    error NotOwner(address caller);
    error NotWriter(address caller);
    error ConflictingAudit(bytes32 auditId);
    error ZeroAuditId();

    constructor(address writer_) {
        owner = msg.sender;
        writer = writer_;
        emit WriterUpdated(address(0), writer_);
    }

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner(msg.sender);
        _;
    }

    modifier onlyWriter() {
        if (msg.sender != writer) revert NotWriter(msg.sender);
        _;
    }

    /// @notice Rotate the writer address (owner only), e.g. to replace a
    ///         compromised or deprecated signing key without redeploying.
    function setWriter(address newWriter) external onlyOwner {
        require(newWriter != address(0), "zero writer");
        emit WriterUpdated(writer, newWriter);
        writer = newWriter;
    }

    /// @notice Anchor an audit digest. Idempotent for exact duplicates.
    /// @param auditId      Deterministic bytes32 key (see README for the
    ///                     canonical encoding) for the audit event.
    /// @param agentId      Deterministic bytes32 key for the agent identity.
    /// @param outputDigest The SHA-256 digest of the canonical report JSON.
    /// @param timestamp    UTC epoch seconds of the audit event.
    function anchorAudit(
        bytes32 auditId,
        bytes32 agentId,
        bytes32 outputDigest,
        uint64 timestamp
    ) external onlyWriter {
        if (auditId == bytes32(0)) revert ZeroAuditId();
        if (auditExists[auditId]) {
            AuditRecord memory existing = audits[auditId];
            if (existing.agentId != agentId || existing.outputDigest != outputDigest) {
                revert ConflictingAudit(auditId);
            }
            return; // exact duplicate: idempotent no-op
        }
        auditExists[auditId] = true;
        audits[auditId] = AuditRecord(agentId, outputDigest, timestamp);
        emit AuditAnchored(auditId, agentId, outputDigest, timestamp);
    }

    /// @notice Read the anchored record for an audit ID. Returns zeroed fields
    ///         if the audit ID was never anchored.
    function getAudit(bytes32 auditId)
        external
        view
        returns (bytes32 agentId, bytes32 outputDigest, uint64 timestamp)
    {
        AuditRecord memory record = audits[auditId];
        return (record.agentId, record.outputDigest, record.timestamp);
    }
}
