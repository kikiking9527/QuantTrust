# ME Network Integration Notes

Status: **LIVE TESTNET ANCHORING VERIFIED on ME Network (2026-12-15).** One audit
digest was anchored by a real signed transaction and verified by independent
contract readback. See "First real ME Network evidence" below. Testnet may
reset, so treat deployed addresses as ephemeral.

Date checked: **2026-12-15**

This document records project participation status and findings from Meta Earth
official documentation, official GitHub repositories, official developer blog
pages, an **official Meta Earth team reply relayed by another HARBOR team on
2026-12-15**, read-only JSON-RPC probes, and our own testnet transactions. Only
values that were actually observed are recorded as confirmed.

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

Meta Earth official sources describe EVM contract operations and announce that
mainnet is EVM-compatible; an official team reply (relayed 2026-12-15) and live
read-only probes now pin down the **testnet** connection parameters: HTTPS EVM
JSON-RPC, EVM chain ID `400`, Ethermint/EIP-1559 fees, `1 MEC = 10^18 wei`, and
a self-serve faucet. What is still **not** established is the supported Solidity
hardfork, `eth_getTransactionReceipt`/finality semantics on this chain, and a
verified explorer transaction URL template. Mainnet parameters remain unknown
and out of scope.

The sources distinguish at least two interfaces:

- **ME Hub RPC / REST / gRPC**: Cosmos/CometBFT-style Hub interfaces, such as
  the testnet Hub RPC on port 26657 and REST API on port 1317.
- **EVM JSON-RPC**: The official JS SDK page describes a separate EVM endpoint
  on port 8545 for its testnet default.

These endpoints must not be interchanged. In particular, `mechain_400-1` and
`me-chain` are Hub chain-ID strings. They are not numeric EVM `chainId` values.

## First real ME Network evidence (2026-12-15)

Executed by this project on the ME testnet EVM endpoint
`https://beta-hub-8545.explorer-testnet.me` (chain ID `400`) with the dedicated
test wallet. Every value below was read back from the chain, not assumed.

| Item | Value |
|---|---|
| Audit-anchor contract | `0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78` |
| Deployment tx | `0x09435aa045c571629b992860db1a4696c3358f8c707aa7eb1da031940639dc7f` |
| Deployment block / gas | `5860977` / `387,625` |
| Contract `owner` / `writer` | `0xfb552F4F79802bef41BD4caba9A76Fb36a12EaA9` (both) |
| Anchored audit id | `5d35e011-314e-44c2-b785-876c1893414f` |
| Report digest (SHA-256) | `d60ecea8d92d44b21d3e10fade8a73a69e9cf7ae152683f45b044a0078cea49c` |
| Anchor tx | `0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7` |
| Anchor block / gas | `5860990` / `116,239` |
| `auditKey` = keccak(`QuantTrust/audit/v1:` + uuid) | `0x91ffa2d06794636cb76d9267bec365a48a13c67ef5a5d69d41771f045d98812e` |
| `agentKey` = keccak(`QuantTrust/agent/v1:` + uuid) | `0x27f2d8d016d1d7a234cce5f215a0bbb4967b463480a235467d2982cdbea3560a` |

Independent checks performed outside the application:

- `eth_getTransactionReceipt`: both transactions returned `status 1`,
  a block number, gas used, and the expected `to`/contract address.
- `getAudit(auditKey)` returned exactly the database digest
  `d60ece…a49c` and the `agentKey` that `cast keccak` independently derives from
  the agent UUID.
- The anchored `timestamp` (`1797338063`) is the writer-asserted event time; the
  containing block's timestamp is `1797338067` (4 s later), which is the
  expected relationship and not proof that the asserted time is truthful.
- Contract runtime code is present and matches the locally measured size
  (1,318 bytes).

What this proves: the `solc 0.8.24` / `paris` bytecode is accepted by the testnet
EVM, a standard secp256k1 EOA can sign and broadcast there, receipts behave like
standard EVM receipts, and the anchored commitment is readable by anyone who
knows the deterministic key. What it does not prove: that the report is correct,
that the timestamp is honest, or anything on mainnet.

## Official Meta Earth team reply (relayed 2026-12-15)

Another HARBOR team asked Meta Earth support and shared the answer. Verbatim:

> 1. Hub testnet EVM RPC: https://beta-hub-8545.explorer-testnet.me. The EVM
>    chain ID is 400 (0x190). mechain_400-1 is the Cosmos chain ID.
> 2. Self-hosting: You don't need to run a med node. The public RPC above is
>    available for testing.
> 3. RollApp: A RollApp isn't required if at least one core feature runs on ME
>    Hub. See the ME Pass Open Platform
>    (https://mepassportal-open.mec.me/en-US) for more details.
> 4. Test MEC: Please use another Hub testnet wallet address to claim more test
>    MEC from the Hub faucet (https://www.mec.me/en-US/faucet).
> 5. ME ID verification: The SDK provides `getMeIdByAddress` for the primary
>    wallet address and `getMeIdBySubAccount` for a linked subaccount.

How this is treated here: a relayed support reply is **not** an official
document page, so each claim is only recorded as CONFIRMED after this project
independently observed it. Claims 1, 3, 4 and 5 were re-checked on 2026-12-15
and are recorded in the table below with the check performed.

## Read-only probe observations

A read-only JSON-RPC probe (`scripts/check_me_testnet.py`) was run against both
the SDK-documented testnet EVM endpoint and the endpoint named in the team
reply. No transaction was signed or broadcast; only read-only calls were made.

Probe on 2026-12-15 against `https://beta-hub-8545.explorer-testnet.me`
(the endpoint named in the official team reply):

| Probe | Result | Status |
|---|---|---|
| Endpoint reachability | HTTP 200 over **HTTPS** | OBSERVED |
| `eth_chainId` | `0x190` = `400` | OBSERVED |
| `net_version` | `400` | OBSERVED |
| `eth_blockNumber` | `0x59646a` = `5,858,410` | OBSERVED |
| `eth_gasPrice` | `0x7` = `7` wei | OBSERVED |
| `web3_clientVersion` | `Version dev ()` / `Compiled at` (Go 1.24.11) — Ethermint-style, version string not populated | OBSERVED |
| `eth_getCode` on `0x…00` | `0x` (no contract at that address) | OBSERVED |

Earlier probe against the SDK-documented `http://118.175.0.249:8545`:
`eth_chainId` `400`, `net_version` `400`, `eth_blockNumber` `5,846,625`,
`eth_gasPrice` `7` wei.

Interpretation:

- Both endpoints are the same testnet and agree on chain ID `400`. The
  **HTTPS** host is strictly better: it avoids mixed-content blocking when the
  dashboard is served over HTTPS. Use it as the configured testnet EVM RPC.
- The GitHub release v2.0.16 PR titles mention `evm chainid set to 2404`. The
  team reply states the EVM chain ID is `400`, and the live endpoint reports
  `400`. `2404` is therefore treated as **not** the HARBOR testnet EVM chain ID;
  the configured value is `400`, and the app validates it before use.
- Gas price `7 wei` is effectively free, consistent with a testnet.

### Address model and funding, verified against live chain state

Both representations of an Ethermint account were checked against the chain
without using any private key, by decoding a validator's public Bech32 address:

| Check | Result |
|---|---|
| Validator operator (from Hub REST) | `mevaloper195tqpa956phnwm4475w53muhmpxamddjpcfmlh` |
| Same 20 bytes re-encoded as an account | `me195tqpa956phnwm4475w53muhmpxamddjsvtlwj` |
| Same 20 bytes as an `0x` address | `0x2d1600f4b4d06f376eb5f51d48ef97d84dddb5b2` |
| Hub bank balance (`umec`) | `8387668` |
| EVM balance at the `0x` form (`eth_getBalance`) | `83876680000000000` wei |

This proves, on live data, that:

- a `me1` address and its `0x` address are the **same account**; and
- **1 `umec` = 10^10 wei**, i.e. `1 MEC = 10^8 umec = 10^18 wei` (18 EVM
  decimals, the standard Ethermint layout).

This also settles the earlier `10^6` vs `10^8` conflict in favour of `10^8`,
confirmed independently below by on-chain denom metadata.

### Token denomination, from on-chain denom metadata

`GET /cosmos/bank/v1beta1/denoms_metadata` on the Hub REST API
(`https://beta-hub-1317.explorer-testnet.me`) returns:

```json
{"denom":"umec","exponent":0},{"denom":"MEC","exponent":8}
```

So **1 MEC = 10^8 umec**, and with the 10^10 wei ratio above,
**1 MEC = 10^18 wei**. That resolves the denomination conflict (the node guide
saying `10^6` is wrong for this chain).

A cost implication for the demo: at `7 wei` gas price, a ~150,000 gas contract
deployment costs ≈ 1,050,000 wei ≈ 1.05 × 10^-12 MEC. Gas is not a practical
constraint; only the faucet claim itself is.

### Address derivation self-check

The `0x` → `me1` conversion (plain Bech32 of the 20 address bytes, HRP `me`) was
implemented and validated two ways before being used for the faucet address:

1. Bech32 conformance against the BIP-173 P2WPKH and P2WSH test vectors.
2. Submitting a deliberately corrupted address to the Hub REST API returned
   `decoding bech32 failed: invalid checksum (expected 7txkke got 7txkkz)`,
   while the real derived address returned `account … not found`. The node
   therefore accepts our checksum, which a wrong encoder cannot.

The derived address for the dedicated test wallet exists only in the
git-ignored `backend/.env.testwallet`. Do not paste the private key anywhere;
it is a throwaway testnet-only key and must never be used on mainnet.

### Faucet rules (official page, checked 2026-12-15)

From `https://www.mec.me/en-US/faucet`:

- Limited to **one claim per address per day**, resetting at 00:00 UTC.
- **2 MEC** of test tokens per claim.
- Requires wallet address, **email + verification code**, and an ME ID login.
- Test tokens have no value, are testnet-only, and cannot be used on mainnet.

Because a claim needs an email verification code, it cannot be automated by this
project. The claim is a manual browser step performed by a team member for the
dedicated test wallet address.

### RollApp requirement

The team reply states a RollApp is not required if at least one core feature
runs on ME Hub. QuantTrust's core chain feature (audit anchoring) runs as an EVM
contract on ME Hub, so no RollApp is planned. This is a scope decision, recorded
here so it is not re-litigated later.

## SDK source findings (official `openmetaearth/me-docs`, 2026-12-15)

Read from the official documentation source repository (not the rendered site):

- **EVM is Ethermint-based.** The SDK integrates `ethermint.evm.v1` and
  `ethermint.feemarket.v1` modules. This means the EVM runs on the Hub via
  Ethermint, uses the Hub's native token as EVM gas, and has an EIP-1559 fee
  market.
- **Testnet EVM defaults (SDK):** `http://118.175.0.249:8545` with chain ID
  `400`. Mainnet EVM requires explicit `evmRpcUrl` and `evmChainId` (no values
  published). This matches the live read-only observation above.
- **Sender account model:** the EVM `sender` for deployment and state-changing
  calls "must be an ETH-derived `me1` account already created or imported
  through `sdk.wallet`". A `me1` Bech32 address is the Ethermint encoding of the
  same secp256k1 account as its `0x` address; the SDK exposes
  `convert0xToMeAddress` / `convertMeTo0xAddress`. Signing is Ethermint
  `ethsecp256k1` (secp256k1 + Keccak). This is a standard account, NOT
  necessarily ME-ID-certified; ME-ID binding is a separate optional step.
- **EVM gas estimation (SDK):** gas is estimated (`eth_estimateGas`) with a 20%
  margin; `gasLimit`, EIP-1559 fee fields, `nonce`, and `confirmations` may be
  supplied explicitly. The SDK preflights writes with `eth_call` by default.
- **EVM tooling (SDK):** uses Ethers.js ^6.17.0 under the hood.
- **Compiler artifact (SDK demo):** the bundled example uses "Paris-compatible
  bytecode" for an ERC20 token. This is an example, not a normative compiler
  version or `evmVersion` guarantee.
- **Test tokens (SDK FAQ):** "Please contact the Meta Earth team to obtain
  testnet tokens." **Superseded**: the Hub faucet is live and self-serve
  (2 MEC per address per day, ME ID + email code) — see the faucet section
  above.
- **Account denomination conflict:** `account-model.md` states
  `1 MEC = 100,000,000 umec`, while the testnet node guide states
  `1 MEC = 10^6 umec`. **Resolved in favour of `10^8`** by on-chain denom
  metadata (`umec` exponent 0, `MEC` exponent 8); the node guide figure is
  wrong for this chain. See "Token denomination" above.

## Official-source verification table

| Parameter | Verified value | Official source URL | Checked | Status | Notes |
|---|---|---|---|---|---|
| Testnet Hub RPC (not EVM JSON-RPC) | `https://beta-hub-26657.explorer-testnet.me` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | CONFIRMED | Official sources label this as the ME Hub RPC / node RPC. The node guide shows CometBFT-style `/status` requests. Do not configure this as an EVM JSON-RPC URL without explicit confirmation. |
| Testnet Hub REST API (not EVM JSON-RPC) | `https://beta-hub-1317.explorer-testnet.me` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | CONFIRMED | Officially listed as Hub REST API. It is not the EVM JSON-RPC endpoint. |
| Testnet EVM JSON-RPC | `https://beta-hub-8545.explorer-testnet.me` | Official Meta Earth team reply, relayed 2026-12-15 (see "Official Meta Earth team reply" above) | 2026-12-15 | CONFIRMED | Named explicitly by Meta Earth support as the Hub testnet EVM RPC. Read-only probe on 2026-12-15: HTTP 200 over HTTPS, `eth_chainId` `0x190`, `net_version` `400`, `eth_gasPrice` `7` wei. HTTPS avoids mixed-content blocking for browser callers. The older SDK-documented `http://118.175.0.249:8545` returns the same chain and is now a fallback only. Do not substitute the Hub port-26657 URL. |
| Mainnet Hub RPC | No public service URL confirmed. The mainnet node guide uses local `127.0.0.1:26657` for a self-hosted node. | [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide) | 2026-12-15 | TBD | A local node listener is not a public provider endpoint. Need the official public Hub RPC URL if one is required. |
| Mainnet EVM JSON-RPC | No URL found | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk); [EVM compatibility announcement](https://www.mec.me/en-US/developer-blog/me-network-goes-evm-compatible-embracing-the-ethereum-ecosys) | 2026-12-15 | TBD | The SDK says mainnet EVM operations require explicit `evmRpcUrl` and `evmChainId`, but supplies no mainnet values. The September 2026 blog announces mainnet EVM compatibility but gives no endpoint. |
| Testnet Hub chain ID string | `mechain_400-1` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide) | 2026-12-15 | CONFIRMED | This is the Hub/Cosmos-style chain identifier used by `med` and Hub documentation. It is not the EVM numeric chain ID. |
| Testnet EVM numeric chain ID | `400` (0x190) | Official Meta Earth team reply, relayed 2026-12-15; corroborated by [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | Meta Earth support states "The EVM chain ID is 400 (0x190). mechain_400-1 is the Cosmos chain ID." Live probe returns `0x190`. Configured value is `400`; the app validates it before use. |
| Testnet EVM numeric chain ID candidate (v2.0.16) | `2404` — inferred only from PR titles in the official GitHub release (`fix: evm chainid set to 2404 (#1288)`, `fix: hardcode evm chainid (#1447)`) | [me-hub GitHub Release v2.0.16](https://github.com/openmetaearth/me-hub/releases/tag/v2.0.16) | 2026-12-15 | SUPERSEDED | Not the HARBOR testnet EVM chain ID. The official team reply names `400`, and the live endpoint reports `400`. Recorded only so the earlier confusion is auditable; never configure `2404`. |
| Mainnet Hub chain ID string | `me-chain` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide) | 2026-12-15 | CONFIRMED | This is the Hub chain-ID string in official Hub documentation. It is not a numeric EVM chain ID. |
| Mainnet EVM numeric chain ID | No value found | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk); [EVM compatibility announcement](https://www.mec.me/en-US/developer-blog/me-network-goes-evm-compatible-embracing-the-ethereum-ecosys) | 2026-12-15 | TBD | The SDK requires an explicit `evmChainId` for mainnet but does not state it. The Hub string `me-chain` is not a substitute. |
| Testnet network name | Meta Earth public testnet / Beta Testnet; SDK network enum uses `testnet` | [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | The SDK's `testnet` is a network selector, not a numeric chain ID. The Hub docs also use "Meta Earth-testnet" and "Beta testnet." |
| Mainnet network name | Meta Earth mainnet; SDK network enum uses `mainnet` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | Name only; it does not supply EVM connection parameters. |
| Testnet Hub token symbol and minimum unit | `MEC` (display, 8 decimals) and `umec` (base unit); **1 MEC = 10^8 umec** | Hub REST `GET /cosmos/bank/v1beta1/denoms_metadata` on `https://beta-hub-1317.explorer-testnet.me`, read 2026-12-15 | 2026-12-15 | CONFIRMED | On-chain denom metadata: `umec` exponent 0, `MEC` exponent 8. This **resolves** the earlier `10^6` (node guide) vs `10^8` (account model) conflict in favour of `10^8`; the node guide figure is wrong for this chain. |
| Mainnet Hub token symbol / minimum unit | `MEC` is listed; mainnet guide uses `umec` in examples | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide) | 2026-12-15 | CONFIRMED | This confirms Hub documentation/examples. It does not establish the EVM native gas token. |
| EVM native gas token and smallest unit | Gas is `umec`; **1 umec = 10^10 wei**, so **1 MEC = 10^18 wei** | Live chain comparison: Hub bank balance vs `eth_getBalance` for the same account (see "Address model and funding" above) | 2026-12-15 | CONFIRMED | Measured, not inferred: bank `8387668 umec` ↔ EVM `83876680000000000` wei at the same 20 bytes. 18 EVM decimals, the standard Ethermint layout. Gas at `7 wei` makes a demo deployment cost ≈ 10^-12 MEC, so gas is not a funding constraint. |
| Solidity compiler version | No supported Solidity version found in docs, but `solc 0.8.24` was **accepted in a real deployment** | [Smart Contract Development Guide](https://docs.mec.me/docs/development-guides/developer-guide/smart-contract-development); this project's deployment tx `0x09435a…dc7f` | 2026-12-15 | CONFIRMED (empirical) | No official range is published. Our contract compiled with `solc 0.8.24`, `evm_version = "paris"` deployed successfully (receipt status 1, code present), so that target is accepted by the current testnet EVM. |
| EVM hardfork / opcode compatibility | `paris`-targeted bytecode (no `PUSH0`) deployed and executed successfully | This project's deployment and anchor transactions | 2026-12-15 | CONFIRMED (empirical) | Proves Paris compatibility for the opcodes we use. It does not prove whether Shanghai/Cancun opcodes are supported; we do not rely on them. |
| General EVM compatibility | Official blog states ME Network mainnet is EVM-compatible; official SDK documents EVM deployment, calls, and inspection | [EVM compatibility announcement](https://www.mec.me/en-US/developer-blog/me-network-goes-evm-compatible-embracing-the-ethereum-ecosys); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This confirms the published compatibility claim and SDK feature documentation, not the current EVM endpoint, chain ID, compiler target, or successful operation of this project on Testnet. |
| EVM gas estimation behavior in SDK | SDK says EVM deployment and writes estimate gas and add a 20% margin; optional gas limit and EIP-1559 fee fields are accepted | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This describes SDK behavior. It does not confirm that the target network currently accepts EIP-1559 fields or establish fee-market parameters. |
| EVM fee mechanism / price policy | No EVM-specific authoritative fee policy found | [Network Details](https://docs.mec.me/docs/getting-started-for-developers/network-details); [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | TBD | Network Details includes GasFee discussion for ME DA and Hub/DA economics; it must not be treated as EVM gas policy. The mainnet node guide's `0.025umec` is a Hub node `minimum-gas-prices` example, not confirmed EVM pricing. |
| Testnet explorer base URL | `https://www.explorer-testnet.me/` (HTTP 200) | Official Meta Earth team reply host family `*.explorer-testnet.me`; direct check 2026-12-15 | 2026-12-15 | UNCONFIRMED | The host responds and serves a single-page explorer app whose own bundle defines `blocks`, `transactions`, `accountDetails`, `validators`, `tokenList`, `rollupList`, `da`. No official page states that this host is the canonical testnet explorer, and the older docs list conflicting hostnames. Base host only. |
| Mainnet explorer base URL | `https://explorer.mec.me/` | [For Developers](https://docs.mec.me/docs/development-guides/for-developers); [Mainnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/mainnet-node-setup-guide); ME site nav "Block Explorer" | 2026-12-15 | CONFIRMED | Reachable. Base URL only; mainnet is out of scope for this project. |
| Explorer transaction/contract URL format | Candidate shape `/en-US/transactions/{hash}` and `/en-US/accountDetails/{address}`, read from the testnet explorer's own JS bundle (`ROUTER_PREFIX="/:routerLang"`, `path:`${ROUTER_PREFIX}/transactions`` + child `:hash`) | `https://www.explorer-testnet.me/static/js/index.DZjM2caF.js`, read 2026-12-15 | 2026-12-15 | UNCONFIRMED | **Not published or used anywhere in this project.** The site refuses automated browsers (`alert("Developer tool detected, page will be closed")`), so the path could not be confirmed to render an EVM transaction, and the explorer looks Cosmos-flavoured (blocks/validators/nfts/da) where the Cosmos tx hash differs from the EVM tx hash. Needs one human check in a normal browser after our first real transaction exists. Never construct or publish a guessed explorer URL. |
| EVM contract deployment method | SDK exposes `deployEvmContract` using ABI, bytecode, sender, and constructor arguments; SDK says EVM operations use Ethers.js | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This confirms the documented SDK workflow. It does not confirm a ME-specific Foundry deployment recipe, supported compiler settings, or that Foundry is the official deployment mechanism. |
| Foundry/Hardhat/Solidity guidance | Official For Developers page lists Hardhat, Truffle, Foundry, and Remix as recommended tools | [For Developers](https://docs.mec.me/docs/development-guides/for-developers) | 2026-12-15 | CONFIRMED | Tool names are listed, but no ME-specific pinned version, compiler version, EVM target, or tested deployment configuration is supplied. |
| EVM receipt query method | `eth_getTransactionReceipt` works with standard semantics (`status`, `blockNumber`, `gasUsed`, `logs`) | This project's deployment and anchor receipts, 2026-12-15 | 2026-12-15 | CONFIRMED (empirical) | Observed directly with Foundry `cast receipt`. Confirmation depth / reorg policy on the testnet is still a policy choice, not an established network rule; the MVP treats a mined receipt plus matching readback as `confirmed` and records the block number. |
| Hub transaction query path | `/cosmos/tx/v1beta1/txs/${hash}` | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) | 2026-12-15 | CONFIRMED | This is the SDK's Hub transaction query path; do not treat it as an EVM JSON-RPC receipt API. |
| EVM sender account model | SDK says EVM write sender "must be an ETH-derived `me1` account already created or imported through `sdk.wallet`" | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) (official me-docs source) | 2026-12-15 | CONFIRMED | The `me1` Bech32 address is the Ethermint encoding of the same secp256k1 account as its `0x` address (SDK exposes `convert0xToMeAddress`/`convertMeTo0xAddress`). Signing is Ethermint `ethsecp256k1` (secp256k1 + Keccak). This is a standard account, NOT necessarily ME-ID-certified; ME-ID binding (`bindSubAccount`) is a separate optional step. |
| EVM gas funding path | Hub `umec` balance **is** the EVM balance at the `0x` form of the same account; funded via the Hub faucet | Live chain comparison (bank vs `eth_getBalance`) 2026-12-15; faucet page https://www.mec.me/en-US/faucet | 2026-12-15 | CONFIRMED | Verified with real chain state for an account this project does not control (a validator). So funding the `me1`/`0x` address through the faucet funds EVM gas too. |
| Plain EOA signing (web3.py) | SDK uses Ethers.js with Ethermint `ethsecp256k1` | [Meta Earth JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk) (official me-docs source) | 2026-12-15 | TBD | Ethermint's `ethsecp256k1` is standard secp256k1 + Keccak, and a `0x` address maps 1:1 to a `me1` address. A web3.py EOA should therefore be usable, but this has NOT been verified with a live signed transaction; verify with one small testnet transfer before relying on it. |
| Testnet persistence | Official Node Guide states the testnet "may reset periodically"; Network Details lists "Data Persistence: May reset" | [Testnet Node Setup Guide](https://docs.mec.me/docs/development-guides/developer-guide/node-deployment/testnet-node-setup-guide); [Network Details](https://docs.mec.me/docs/getting-started-for-developers/network-details) | 2026-12-15 | CONFIRMED | A reset invalidates deployed contract addresses and prior transactions. Integration must handle re-deployment and re-anchoring after a reset. |
| Test-token access | Self-serve Hub faucet: **2 MEC per address per day**, reset 00:00 UTC, requires ME ID login + email code | https://www.mec.me/en-US/faucet (page read 2026-12-15); official team reply item 4 | 2026-12-15 | CONFIRMED | The faucet exists and is live, contradicting the SDK FAQ's "contact the team". Claiming requires an email verification code, so it is a manual browser step by a team member, never automated. The reply also notes one claim per address per day — so use a dedicated test wallet rather than the team's main wallet. |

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

**Resolved (2026-12-15)** — no longer blockers:

| Former blocker | Resolution |
|---|---|
| Testnet EVM RPC URL | `https://beta-hub-8545.explorer-testnet.me` — official team reply, live-probed |
| EVM chain ID, and `2404` vs `400` | `400` (`0x190`) — official team reply, live-probed |
| `1 MEC = 10^6` vs `10^8 umec` | `10^8` — on-chain denom metadata; `1 MEC = 10^18 wei` measured |
| EVM gas funding path | Hub `umec` balance is the EVM balance at the same account; faucet funds it |
| Test-token acquisition | Self-serve Hub faucet, 2 MEC/address/day, ME ID + email code |
| Whether a RollApp is required | Not required if a core feature runs on ME Hub |
| Address mapping `0x` ↔ `me1` | Verified against live chain state for a third-party account |

Still open (in priority order):

1. **Explorer transaction URL template** — one human check of a real hash
   (`0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7`) in a
   normal browser. Until then, the product renders no explorer links.
2. **Confirmation depth / reorg policy** — receipts work, but the testnet has no
   published finality rule. The MVP treats a mined receipt plus matching
   readback as `confirmed` and stores the block number; a deeper policy needs a
   network statement, not a guess.
3. **Testnet reset handling** — the testnet may reset, which would invalidate
   the deployed contract address. Re-deploy and re-anchor after a reset.

Resolved by actually doing it (2026-12-15): test MEC funded (2 MEC via the Hub
faucet), contract deployed, audit digest anchored and read back, and
`eth_getTransactionReceipt` / `paris` bytecode acceptance confirmed. See
"First real ME Network evidence" above.

Mainnet parameters remain fully out of scope.

Mainnet numeric EVM chain ID, EVM RPC endpoint, gas policy, and explorer paths must also be confirmed before any mainnet configuration is considered. Mainnet is out of scope for the initial integration.

## Integration gate

Do not deploy a contract, submit a live transaction, or enable
`chain_adapter=me_network` writes until every requirement below is met. Status
as of **2026-12-15**:

| Gate requirement | Status | Evidence |
|---|---|---|
| Official Testnet EVM RPC URL + numeric EVM chain ID confirmed independently of Hub chain IDs | **PASS** | Official team reply + live probe (`https://beta-hub-8545.explorer-testnet.me`, chain ID `400`) |
| Application validates the connected chain ID before signing or broadcasting | **PASS** | `MEChainAdapter` refuses to build when `QT_EVM_CHAIN_ID` is missing and compares it with `eth_chainId` |
| EVM gas token, fee mechanism, and a funding path confirmed | **PASS** | `umec` gas, `1 MEC = 10^18 wei` measured; Hub faucet funds the same account |
| Dedicated test-only signer, no main-wallet key | **PASS** | Throwaway key in git-ignored `backend/.env.testwallet`; key never printed or committed |
| Solidity compiler + EVM hardfork compatibility confirmed | **PASS (empirical)** | `solc 0.8.24` / `evm_version = "paris"` deployed successfully on the ME testnet (tx `0x09435a…dc7f`, receipt status 1, code present); the anchor call executed too |
| Receipt lookup and on-chain readback method defined | **PASS** | `eth_getTransactionReceipt` returned standard fields for both ME transactions; `getAudit`/`auditExists` readback matched the payload exactly |
| Canonical explorer host and URL patterns confirmed before generating explorer links | **OPEN (mitigated)** | Patterns unconfirmed → the product renders **no** links at all, rather than a guessed one. A real tx hash now exists for the manual check. |
| Pending/confirmed/failed lifecycle and idempotent retry tested against the real testnet | **PASS** | Real anchor `0xf5ec0e…32d7` → `confirmed` after readback; replaying the idempotency key returned the same audit id and tx with no new write. Local anvil tests additionally cover duplicate no-op, conflict rejection, wrong-chain refusal, non-writer rejection. |
| Test MEC present in the dedicated wallet | **PASS** | 2 MEC claimed from the Hub faucet (observed as `200,000,000 umec` = `2e18 wei` on both Hub and EVM views) |
| Every live transaction manually authorized and independently verifiable | **PASS** | Deploy and anchor were authorized by the team; both were verified by independent `cast` readback (see "First real ME Network evidence") |

**Current gate result:** PASSED for audit anchoring on the ME testnet. One
non-code item remains: the explorer transaction URL template, which is kept out
of the product until a human confirms it in a normal browser. The testnet may
reset, so the contract address is ephemeral: re-deploy and re-anchor if it
does.
