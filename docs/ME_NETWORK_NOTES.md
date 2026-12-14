# ME Network Integration Notes

Status: **BLOCKED — live Testnet integration is not yet safe to enable.**

Date checked: **2026-12-15**

This document records project participation status and findings from Meta Earth
official documentation, official GitHub repositories, and official developer
blog pages. No RPC endpoint was probed, no contract was deployed, and no
transaction was broadcast as part of this research.

Status labels:
- **CONFIRMED** — explicitly stated in an official source, with the scope and
  layer noted.
- **UNCONFIRMED** — an official source gives a value or example, but it is
  ambiguous, example-only, apparently superseded, or conflicts with another
  official source.
- **TBD** — no sufficiently specific official value was found.

Do not convert Hub/Cosmos parameters into EVM parameters by inference.

## Participation & event status

According to the existing project notes, as confirmed by the team lead on
2026-12-14:

- Team `woodgatea`: HARBOR registration confirmed.
- All listed team members: ME ID advanced certification confirmed.
- HARBOR submission deadline recorded by the team: **2026-12-21 15:59 UTC**.

These are team-reported participation facts, not independently verified from
the official event system in this research.

## Findings summary

Meta Earth official sources now describe EVM contract operations and announce
that mainnet is EVM-compatible. This does **not** by itself establish the
current production-ready EVM endpoint, numeric EVM chain IDs, fee currency,
supported hardfork, or a usable explorer URL pattern.

The sources distinguish at least two interfaces:

- **ME Hub RPC / REST / gRPC**: Cosmos/CometBFT-style Hub interfaces, such as
  the testnet Hub RPC on port 26657 and REST API on port 1317.
- **EVM JSON-RPC**: The official JS SDK page describes a separate EVM endpoint
  on port 8545 for its testnet default.

These endpoints must not be interchanged. In particular, `mechain_400-1` and
`me-chain` are Hub chain-ID strings. They are not numeric EVM `chainId` values.

## Read-only probe observations

A read-only JSON-RPC probe (`scripts/check_me_testnet.py`) was run against the
SDK-documented testnet EVM default endpoint. No transaction was signed or
broadcast; only read-only calls were made. These are observations, not official
confirmation.

| Probe | Result | Status |
|---|---|---|
| Endpoint | `http://118.175.0.249:8545` | responsive (read-only) |
| `eth_chainId` | `400` (0x190) | OBSERVED |
| `net_version` | `400` | OBSERVED |
| `eth_blockNumber` | `5846625` (0x593661) | OBSERVED |
| `eth_gasPrice` | `7` wei (0x7) | OBSERVED |

Interpretation:

- The SDK-documented testnet EVM endpoint is **live** and reports numeric chain
  ID `400`, consistent with the SDK's documented default.
- The GitHub release v2.0.16 PR titles mention `evm chainid set to 2404`. This
  **conflicts** with the live observation of `400`. The `2404` change may target
  a different environment (e.g. a rollup layer or an unpublished upgrade) or may
  not be deployed to this public endpoint. This remains **UNRESOLVED**.
- Gas price `7 wei` is effectively free, consistent with a testnet.

## Official-source verification table

| Parameter | Verified value | Official source URL | Checked | Status | Notes |
|---|---|---|---|---|---|
| Testnet Hub RPC (not EVM JSON-RPC) | `https://beta-hub-26657.explorer-testnet.me` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | CONFIRMED | Official sources label this as the ME Hub RPC / node RPC. The node guide shows CometBFT-style `/status` requests. Do not configure this as an EVM JSON-RPC URL without explicit confirmation. |
| Testnet Hub REST API (not EVM JSON-RPC) | `https://beta-hub-1317.explorer-testnet.me` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | CONFIRMED | Officially listed as Hub REST API. It is not the EVM JSON-RPC endpoint. |
| Testnet EVM JSON-RPC | Official JS SDK page calls `http://118.175.0.249:8545` the testnet EVM default | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | UNCONFIRMED | An explicit value on an official SDK page. A read-only probe on 2026-12-15 confirmed this endpoint responds and returns chain ID `400` (see Read-only probe observations). It is HTTP, so HTTPS browser apps cannot call it due to mixed content. Still UNCONFIRMED whether this is the current supported endpoint. Do not substitute the Hub port-26657 URL. |
| Mainnet Hub RPC | No public service URL confirmed. The mainnet node guide uses local `127.0.0.1:26657` for a self-hosted node. | [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide) | 2026-12-15 | TBD | A local node listener is not a public provider endpoint. Need the official public Hub RPC URL if one is required. |
| Mainnet EVM JSON-RPC | No URL found | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk); [EVM compatibility announcement](https://www.mec.me/en-US/developer-blog/me-network-goes-evm-compatible-embracing-the-ethereum-ecosys) | 2026-12-15 | TBD | The SDK says mainnet EVM operations require explicit `evmRpcUrl` and `evmChainId`, but supplies no mainnet values. The September 2026 blog announces mainnet EVM compatibility but gives no endpoint. |
| Testnet Hub chain ID string | `mechain_400-1` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | CONFIRMED | This is the Hub/Cosmos-style chain identifier used by `med` and Hub documentation. It is not the EVM numeric chain ID. |
| Testnet EVM numeric chain ID | The JS SDK page gives `400` as the testnet EVM default | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk); [Testnet v2.0.16 upgrade announcement](https://www.mec.me/en-US/developer-blog/meta-earth-beta-testnet-v2-0-16-upgrade-incoming) | 2026-12-15 | UNCONFIRMED | The SDK page describes `400` as the EVM testnet default, and a read-only probe of the SDK endpoint on 2026-12-15 **observed `400` live**. However, the official v2.0.16 announcement says the EVM Chain ID was updated (candidate `2404`, see next row). The live value and the release note conflict; obtain written confirmation of the current value. |
| Testnet EVM numeric chain ID candidate (v2.0.16) | `2404` — inferred only from PR titles in the official GitHub release (`fix: evm chainid set to 2404 (#1288)`, `fix: hardcode evm chainid (#1447)`) | [me-hub GitHub Release v2.0.16](https://github.com/openmetaearth/me-hub/releases/tag/v2.0.16) | 2026-12-15 | UNCONFIRMED | A PR title is not a normative parameter statement. Treat `2404` as a candidate to confirm with Meta Earth, not a configured value. |
| Mainnet Hub chain ID string | `me-chain` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide) | 2026-12-15 | CONFIRMED | This is the Hub chain-ID string in official Hub documentation. It is not a numeric EVM chain ID. |
| Mainnet EVM numeric chain ID | No value found | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk); [EVM compatibility announcement](https://www.mec.me/en-US/developer-blog/me-network-goes-evm-compatible-embracing-the-ethereum-ecosys) | 2026-12-15 | TBD | The SDK requires an explicit `evmChainId` for mainnet but does not state it. The Hub string `me-chain` is not a substitute. |
| Testnet network name | Meta Earth public testnet / Beta Testnet; SDK network enum uses `testnet` | [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | The SDK's `testnet` is a network selector, not a numeric chain ID. The Hub docs also use "Meta Earth-testnet" and "Beta testnet." |
| Mainnet network name | Meta Earth mainnet; SDK network enum uses `mainnet` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | Name only; it does not supply EVM connection parameters. |
| Testnet Hub token symbol and minimum unit | `MEC`; `umec`; official node guide states `1 MEC = 10^6 umec` | [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | CONFIRMED | Confirmed for Hub token denomination as written in the Hub guide. It does not confirm the EVM native gas token or EVM denomination semantics. |
| Mainnet Hub token symbol / minimum unit | `MEC` is listed; mainnet guide uses `umec` in examples | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide) | 2026-12-15 | CONFIRMED | This confirms Hub documentation/examples. It does not establish the EVM native gas token. |
| EVM native gas token and smallest unit | No authoritative EVM-specific statement found | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk); [Network Details](https://docs.mec.me/docs/getting-started-for-developers/network-details) | 2026-12-15 | TBD | Need explicit EVM gas token symbol, denomination/decimals, and whether EVM gas is paid in MEC/umec or another denomination. Hub token data must not be assumed to apply to EVM. |
| Solidity compiler version | No supported Solidity version found | [Smart Contract Development Guide](https://docs.mec.me/docs/development-guides/developer-guide/smart-contract-development); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | TBD | Official sources describe EVM deployment of compiled bytecode but do not specify supported `solc` versions or a required compiler range. |
| EVM hardfork / opcode compatibility | SDK page mentions a "Paris-compatible" artifact in its demo only | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | UNCONFIRMED | This is an example artifact, not a normative statement that the target network supports Paris or excludes later forks such as Shanghai. Need the active EVM revision and the tested compiler `evmVersion`. |
| General EVM compatibility | Official blog states ME Network mainnet is EVM-compatible; official SDK documents EVM deployment, calls, and inspection | [EVM compatibility announcement](https://www.mec.me/en-US/developer-blog/me-network-goes-evm-compatible-embracing-the-ethereum-ecosys); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This confirms the published compatibility claim and SDK feature documentation, not the current EVM endpoint, chain ID, compiler target, or successful operation of this project on Testnet. |
| EVM gas estimation behavior in SDK | SDK says EVM deployment and writes estimate gas and add a 20% margin; optional gas limit and EIP-1559 fee fields are accepted | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This describes SDK behavior. It does not confirm that the target network currently accepts EIP-1559 fields or establish fee-market parameters. |
| EVM fee mechanism / price policy | No EVM-specific authoritative fee policy found | [Network Details](https://docs.mec.me/docs/getting-started-for-developers/network-details); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | TBD | Network Details includes GasFee discussion for ME DA and Hub/DA economics; it must not be treated as EVM gas policy. The mainnet node guide's `0.025umec` is a Hub node `minimum-gas-prices` example, not confirmed EVM pricing. |
| Testnet explorer base URL | Official sources list `https://explorer-testnet.me/` and `https://www.explorer-testnet.me/`; node guide also references `https://explorer-testnet.mechain.io/` for trust-height lookup | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | UNCONFIRMED | Official pages show inconsistent hostnames. The For Developers page labels the explorer "under development." Confirm the canonical current explorer host before publishing links. No EVM transaction or contract URL path was specified. |
| Mainnet explorer base URL | `https://explorer.mec.me/` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide) | 2026-12-15 | CONFIRMED | Base URL only. The exact EVM transaction and contract page paths are not documented in the sources checked. |
| Explorer transaction/contract URL format | No confirmed `/tx/{hash}` or `/address/{address}` pattern found | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | TBD | Need canonical EVM transaction and contract URL templates, including whether the testnet explorer supports EVM records. Never construct or publish a guessed explorer URL. |
| EVM contract deployment method | SDK exposes `deployEvmContract` using ABI, bytecode, sender, and constructor arguments; SDK says EVM operations use Ethers.js | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This confirms the documented SDK workflow. It does not confirm a ME-specific Foundry deployment recipe, supported compiler settings, or that Foundry is the official deployment mechanism. |
| Foundry/Hardhat/Solidity guidance | Official For Developers page lists Hardhat, Truffle, Foundry, and Remix as recommended tools | [For Developers](https://docs.mec.me/docs/development-guides/for-developers) | 2026-12-15 | CONFIRMED | Tool names are listed, but no ME-specific pinned version, compiler version, EVM target, or tested deployment configuration is supplied. |
| EVM receipt query method | SDK EVM operations return transaction hashes and accept a `confirmations` option; no EVM receipt method/path is explicitly documented in the page | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | UNCONFIRMED | SDK's `getTransaction(hash, 'hub')` documents the Cosmos endpoint `/cosmos/tx/v1beta1/txs/${hash}` and is not evidence of an EVM receipt API. Need the supported EVM receipt/status query and confirmation semantics. |
| Hub transaction query path | `/cosmos/tx/v1beta1/txs/${hash}` | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This is the SDK's Hub transaction query path; do not treat it as an EVM JSON-RPC receipt API. |
| EVM sender account model | SDK says EVM write sender "must be an ETH-derived `me1` account already created or imported through `sdk.wallet`" | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | TBD | Need confirmation: must the sender be a ME-ID-bound ETH-derived sub-account, or can any EOA sign? |
| EVM gas funding path | Not documented | — | 2026-12-15 | TBD | Need confirmation whether Hub `umec` balance is the EVM balance at a `0x` address, and how an EVM-derived account is funded on testnet. |
| Plain EOA signing (web3.py) | Not documented | — | 2026-12-15 | TBD | Need confirmation whether a locally-created EOA (e.g. via web3.py) can sign and broadcast EVM transactions directly, or whether SDK wallet import is required. |
| Testnet persistence | Official Node Guide states the testnet "may reset periodically"; Network Details lists "Data Persistence: May reset" | [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide); [Network Details](https://docs.mec.me/docs/getting-started-for-developers/network-details) | 2026-12-15 | CONFIRMED | A reset invalidates deployed contract addresses and prior transactions. Integration must handle re-deployment and re-anchoring after a reset. |
| Test-token access | Official sources give differing guidance: faucet URL is listed; other official pages say faucet is under development or to contact the team | [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide); [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | UNCONFIRMED | Need current EVM-compatible test-token acquisition instructions, eligible token/denomination, limits, and whether the listed faucet funds EVM-derived accounts. The SDK FAQ says contact the Meta Earth team. |

## Important official-source conflicts and limitations

1. **Hub chain ID versus EVM chain ID**
   - Hub docs state testnet `mechain_400-1` and mainnet `me-chain`.
   - The JS SDK separately gives a numeric EVM testnet default of `400`.
   - These are different identifier formats and must be stored/configured separately.
   - The official Testnet v2.0.16 announcement says that the EVM Chain ID was updated, but does not publish the replacement value. Therefore `400` is not safe to treat as current.

2. **Hub RPC versus EVM JSON-RPC**
   - Official Hub endpoint examples use hostnames on ports 26657 and 1317.
   - The JS SDK page gives a distinct EVM JSON-RPC default on port 8545.
   - A Hub RPC URL is not an EVM JSON-RPC URL, and an EVM URL must not be derived by changing the port.

3. **WASM and EVM documentation**
   - Several official ME Hub contract guides focus on WASM/CosmWasm/Rust and `med` CLI commands.
   - The official JS SDK page separately documents EVM bytecode deployment and calls using Ethers.js.
   - The Sept 2026 official blog says ME Network mainnet is EVM-compatible.
   - The existence of WASM support does not establish EVM settings, and WASM deployment instructions do not define the EVM deployment or receipt flow.

4. **RPC and EVM Chain ID updates**
   - The SDK page publishes an EVM default endpoint and numeric chain ID.
   - The v2.0.16 official announcement reports an EVM Chain ID update but omits the replacement value.
   - A later SDK page still shows `400`; the materials checked do not reconcile the announcement with that SDK value.
   - Confirm the currently supported endpoint and chain ID with Meta Earth before enabling writes.

5. **Explorer documentation**
   - Testnet explorer hostnames differ across official pages.
   - At least one official testnet developer page marks the explorer as under development.
   - No verified EVM transaction or contract route template was found. Only base domains may be cited pending confirmation.

6. **Gas and fees**
   - Official documentation includes Hub/Cosmos fee examples and ME DA GasFee descriptions.
   - These are not authoritative EVM gas-price rules.
   - Do not configure EVM gas token, price, EIP-1559 fields, or minimum fees based on those examples.

## Items requiring confirmation from Meta Earth support

Before enabling live Testnet writes, request written confirmation of:

1. Current public **EVM JSON-RPC URL** for Beta Testnet and whether it is HTTPS.
2. Current numeric **EVM chain ID** after the v2.0.16 change (candidate `2404`, from GitHub release PR titles — to be confirmed in writing), and the expected value returned by `eth_chainId`. The expected value must come from official written confirmation, not back-filled from an RPC observation.
3. Current **EVM native gas token symbol, denomination/decimals**, and whether the Testnet faucet funds this account type.
4. Supported fee model and transaction fields: legacy `gasPrice`, EIP-1559 fields, or both; any minimum or recommended values.
5. Supported EVM revision/hardfork and compiler compatibility: `solc` version range and `evmVersion`.
6. Current canonical Testnet explorer domain and exact EVM transaction/contract URL templates.
7. Supported EVM receipt lookup, receipt-status semantics, and confirmation/finality guidance.
8. Test-token request process and any HARBOR-specific integration requirements.
9. **EVM sender account model**: whether the sender must be a ME-ID-bound ETH-derived `me1` sub-account (imported via `sdk.wallet`), or whether a locally-created EOA can sign; and how gas reaches the `0x` address (whether Hub `umec` balance is the EVM balance).

Mainnet numeric EVM chain ID, EVM RPC endpoint, gas policy, and explorer paths must also be confirmed before any mainnet configuration is considered. Mainnet is out of scope for the initial integration.

## Integration gate

Do not deploy a contract, submit a live transaction, or enable `chain_adapter=me_network` until all of the following are satisfied:

- The official current Testnet EVM RPC URL and numeric EVM chain ID are confirmed independently of Hub chain IDs.
- The application can validate the connected chain ID before signing or broadcasting.
- Testnet EVM gas token, fee mechanism, and a funding path are confirmed.
- Solidity compiler and EVM hardfork compatibility are confirmed.
- The contract ABI, deployment process, receipt lookup, and on-chain readback method are defined.
- The canonical explorer host and URL patterns are confirmed before generating explorer links.
- The adapter, pending/confirmed/failed lifecycle, idempotent retry, and on-chain readback tests pass against a controlled test environment.
- A dedicated test-only signer is used. No main wallet key is requested or used.
- Any test transaction is manually authorized and independently verifiable. No transaction hash, address, block, or result is recorded until it actually exists.

**Current gate result:** Not passed. Local/mock work and a no-write implementation skeleton may proceed, but real Testnet writes are blocked.
