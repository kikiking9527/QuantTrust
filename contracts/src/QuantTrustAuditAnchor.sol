// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/// @title QuantTrust Audit Anchor
/// @notice Anchors a SHA-256 digest of an AI agent's output together with
///         minimal audit metadata (agent ID + timestamp).
/// @dev    Stores only compact identifiers and a digest. The full report and
///         any personal data are never stored or emitted. Exact duplicate
///         anchors are idempotent (no-op); conflicting data for the same audit
///         ID reverts. Only the authorized writer may anchor.
///
///         Evidence limits: an entry proves that the writer address submitted
///         that exact commitment at some block. It does NOT prove the report is
///         correct, that the agent did the claimed work, or that the
///         `timestamp` field is truthful — `timestamp` is asserted by the
///         writer. Compare it against block.timestamp before trusting it.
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
    error ZeroAddress();
    error ZeroAuditId();
    error ZeroAgentId();
    error ZeroDigest();

    constructor(address writer_) {
        // Fail fast on a deploy mistake. A zero writer is recoverable via
        // setWriter, but in practice it means the deployment config was wrong.
        if (writer_ == address(0)) revert ZeroAddress();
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
        if (newWriter == address(0)) revert ZeroAddress();
        emit WriterUpdated(writer, newWriter);
        writer = newWriter;
    }

    /// @notice Anchor an audit digest. Idempotent for exact duplicates.
    /// @param auditId      Deterministic bytes32 key (see README for the
    ///                     canonical encoding) for the audit event.
    /// @param agentId      Deterministic bytes32 key for the agent identity.
    /// @param outputDigest The SHA-256 digest of the canonical report JSON.
    /// @param timestamp    UTC epoch seconds of the audit event (writer-asserted).
    function anchorAudit(
        bytes32 auditId,
        bytes32 agentId,
        bytes32 outputDigest,
        uint64 timestamp
    ) external onlyWriter {
        if (auditId == bytes32(0)) revert ZeroAuditId();
        if (agentId == bytes32(0)) revert ZeroAgentId();
        // A real SHA-256 digest is never zero, so a zero digest means the
        // caller built the payload wrong. Reject instead of anchoring nothing.
        if (outputDigest == bytes32(0)) revert ZeroDigest();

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
    ///         if the audit ID was never anchored; use `auditExists` to
    ///         distinguish "not anchored" from a record with zero fields
    ///         (which cannot exist, since zero agent ID and digest are rejected).
    function getAudit(bytes32 auditId)
        external
        view
        returns (bytes32 agentId, bytes32 outputDigest, uint64 timestamp)
    {
        AuditRecord memory record = audits[auditId];
        return (record.agentId, record.outputDigest, record.timestamp);
    }
}
