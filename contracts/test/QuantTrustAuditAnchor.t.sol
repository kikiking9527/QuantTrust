// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {Test} from "forge-std/Test.sol";
import {QuantTrustAuditAnchor} from "../src/QuantTrustAuditAnchor.sol";

// Mirrors the contract event signature so `vm.expectEmit` can match its topic0.
event AuditAnchored(
    bytes32 indexed auditId,
    bytes32 agentId,
    bytes32 outputDigest,
    uint64 timestamp
);

contract QuantTrustAuditAnchorTest is Test {
    QuantTrustAuditAnchor public anchor;

    address public owner = address(0xA11CE);
    address public writer = address(0xB0B);
    address public attacker = address(0xE11E);

    bytes32 internal constant AUDIT_ID = keccak256("QuantTrust/audit/v1:audit-uuid-1234");
    bytes32 internal constant AGENT_ID = keccak256("QuantTrust/agent/v1:agent-uuid-5678");
    bytes32 internal constant DIGEST = bytes32(uint256(0xDEADBEEF));

    function setUp() public {
        vm.prank(owner);
        anchor = new QuantTrustAuditAnchor(writer);
    }

    // ---------------------------------------------------------------- deploy

    function test_constructor_sets_owner_and_writer() public view {
        assertEq(anchor.owner(), owner);
        assertEq(anchor.writer(), writer);
    }

    function test_constructor_rejects_zero_writer() public {
        vm.prank(owner);
        vm.expectRevert(QuantTrustAuditAnchor.ZeroAddress.selector);
        new QuantTrustAuditAnchor(address(0));
    }

    // --------------------------------------------------------------- happy path

    function test_writer_can_anchor_and_emits_event() public {
        vm.prank(writer);
        vm.expectEmit(true, false, false, true);
        emit AuditAnchored(AUDIT_ID, AGENT_ID, DIGEST, 123);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);

        (bytes32 agentId, bytes32 digest, uint64 ts) = anchor.getAudit(AUDIT_ID);
        assertEq(agentId, AGENT_ID);
        assertEq(digest, DIGEST);
        assertEq(ts, 123);
        assertTrue(anchor.auditExists(AUDIT_ID));
    }

    function test_public_mapping_getter_matches_get_audit() public {
        vm.prank(writer);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);

        (bytes32 agentId, bytes32 digest, uint64 ts) = anchor.audits(AUDIT_ID);
        assertEq(agentId, AGENT_ID);
        assertEq(digest, DIGEST);
        assertEq(ts, 123);
    }

    // ------------------------------------------------------- access control

    function test_non_writer_cannot_anchor() public {
        vm.prank(attacker);
        vm.expectRevert(
            abi.encodeWithSelector(QuantTrustAuditAnchor.NotWriter.selector, attacker)
        );
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
    }

    function test_owner_alone_cannot_anchor() public {
        // The owner is not implicitly the writer.
        vm.prank(owner);
        vm.expectRevert(
            abi.encodeWithSelector(QuantTrustAuditAnchor.NotWriter.selector, owner)
        );
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
    }

    function test_owner_can_rotate_writer() public {
        vm.prank(owner);
        anchor.setWriter(attacker);
        assertEq(anchor.writer(), attacker);

        vm.prank(attacker);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        assertTrue(anchor.auditExists(AUDIT_ID));
    }

    function test_rotated_out_writer_loses_access() public {
        vm.prank(owner);
        anchor.setWriter(attacker);

        vm.prank(writer);
        vm.expectRevert(
            abi.encodeWithSelector(QuantTrustAuditAnchor.NotWriter.selector, writer)
        );
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
    }

    function test_non_owner_cannot_rotate_writer() public {
        vm.prank(attacker);
        vm.expectRevert(
            abi.encodeWithSelector(QuantTrustAuditAnchor.NotOwner.selector, attacker)
        );
        anchor.setWriter(attacker);
    }

    function test_writer_cannot_rotate_writer() public {
        // Being the writer does not grant owner rights.
        vm.prank(writer);
        vm.expectRevert(
            abi.encodeWithSelector(QuantTrustAuditAnchor.NotOwner.selector, writer)
        );
        anchor.setWriter(writer);
    }

    function test_owner_cannot_set_zero_writer() public {
        vm.prank(owner);
        vm.expectRevert(QuantTrustAuditAnchor.ZeroAddress.selector);
        anchor.setWriter(address(0));
    }

    // --------------------------------------------------------- idempotency

    function test_exact_duplicate_is_idempotent() public {
        vm.startPrank(writer);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        // Exact duplicate does not revert and does not change the record.
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        vm.stopPrank();

        (,, uint64 ts) = anchor.getAudit(AUDIT_ID);
        assertEq(ts, 123);
    }

    function test_duplicate_with_different_timestamp_keeps_first_record() public {
        // First write wins: the stored entry is immutable after anchoring.
        vm.startPrank(writer);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 999);
        vm.stopPrank();

        (bytes32 agentId, bytes32 digest, uint64 ts) = anchor.getAudit(AUDIT_ID);
        assertEq(agentId, AGENT_ID);
        assertEq(digest, DIGEST);
        assertEq(ts, 123);
    }

    function test_conflicting_agent_id_reverts() public {
        vm.startPrank(writer);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        vm.expectRevert(
            abi.encodeWithSelector(
                QuantTrustAuditAnchor.ConflictingAudit.selector, AUDIT_ID
            )
        );
        anchor.anchorAudit(AUDIT_ID, bytes32(uint256(0xBAD)), DIGEST, 456);
        vm.stopPrank();
    }

    function test_conflicting_digest_reverts() public {
        vm.startPrank(writer);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        vm.expectRevert(
            abi.encodeWithSelector(
                QuantTrustAuditAnchor.ConflictingAudit.selector, AUDIT_ID
            )
        );
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, bytes32(uint256(0xC0FFEE)), 456);
        vm.stopPrank();
    }

    function test_conflict_does_not_overwrite_existing_record() public {
        vm.startPrank(writer);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        try anchor.anchorAudit(
            AUDIT_ID, AGENT_ID, bytes32(uint256(0xC0FFEE)), 456
        ) {} catch {}
        vm.stopPrank();

        (, bytes32 digest,) = anchor.getAudit(AUDIT_ID);
        assertEq(digest, DIGEST);
    }

    function test_distinct_audit_ids_both_anchor() public {
        bytes32 secondId = keccak256("QuantTrust/audit/v1:audit-uuid-9999");
        vm.startPrank(writer);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, DIGEST, 123);
        anchor.anchorAudit(secondId, AGENT_ID, bytes32(uint256(0xFEED)), 124);
        vm.stopPrank();

        assertTrue(anchor.auditExists(AUDIT_ID));
        assertTrue(anchor.auditExists(secondId));
    }

    // --------------------------------------------------------- input checks

    function test_zero_audit_id_reverts() public {
        vm.prank(writer);
        vm.expectRevert(QuantTrustAuditAnchor.ZeroAuditId.selector);
        anchor.anchorAudit(bytes32(0), AGENT_ID, DIGEST, 123);
    }

    function test_zero_agent_id_reverts() public {
        vm.prank(writer);
        vm.expectRevert(QuantTrustAuditAnchor.ZeroAgentId.selector);
        anchor.anchorAudit(AUDIT_ID, bytes32(0), DIGEST, 123);
    }

    function test_zero_digest_reverts() public {
        vm.prank(writer);
        vm.expectRevert(QuantTrustAuditAnchor.ZeroDigest.selector);
        anchor.anchorAudit(AUDIT_ID, AGENT_ID, bytes32(0), 123);
    }

    function test_rejected_input_leaves_no_state() public {
        vm.prank(writer);
        try anchor.anchorAudit(AUDIT_ID, bytes32(0), DIGEST, 123) {} catch {}

        assertFalse(anchor.auditExists(AUDIT_ID));
        (bytes32 agentId, bytes32 digest, uint64 ts) = anchor.getAudit(AUDIT_ID);
        assertEq(agentId, bytes32(0));
        assertEq(digest, bytes32(0));
        assertEq(ts, 0);
    }

    // -------------------------------------------------------------- reads

    function test_get_audit_unset_returns_zeroed_fields() public view {
        (bytes32 agentId, bytes32 digest, uint64 ts) = anchor.getAudit(AUDIT_ID);
        assertEq(agentId, bytes32(0));
        assertEq(digest, bytes32(0));
        assertEq(ts, 0);
        assertFalse(anchor.auditExists(AUDIT_ID));
    }
}
