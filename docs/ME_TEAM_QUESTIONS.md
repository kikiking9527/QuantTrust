# Meta Earth team contact — status

Purpose: track what we needed to confirm from Meta Earth, what is now resolved,
and what (if anything) still needs to be asked.

Status: **most questions answered 2026-12-15** by an official Meta Earth support
reply relayed by another HARBOR team. Confirmed values were moved into
`docs/ME_NETWORK_NOTES.md` with the verification method for each. Only a short
follow-up message remains (section 4).

---

## 1. Reply received (2026-12-15), verbatim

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

Source: relayed by another HARBOR team, not an official document page. Every
claim used by this project was independently re-checked (live probe, on-chain
metadata, official page read) and is recorded with that check in
`docs/ME_NETWORK_NOTES.md`.

## 2. Question status

| # | Question | Status | Answer / evidence |
|---|---|---|---|
| 1 | Public testnet EVM RPC and stability | **ANSWERED** | `https://beta-hub-8545.explorer-testnet.me`, live-probed over HTTPS. Rate limits not stated — treat as a shared public endpoint and keep polling low. |
| 2 | `400` vs `2404` chain ID | **ANSWERED** | `400` (`0x190`); `mechain_400-1` is the Cosmos chain ID. Live `eth_chainId` = `0x190`. |
| 3 | Accepted `evmVersion` / `PUSH0` support | **ANSWERED (empirically)** | `solc 0.8.24` + `evmVersion = "paris"` bytecode deployed and executed successfully on the ME testnet on 2026-12-15. Whether Shanghai/Cancun opcodes are supported is still unknown and unused. |
| 4 | Test token access | **ANSWERED** | Self-serve Hub faucet, 2 MEC per address per day, ME ID login + email code. Manual step; cannot be automated. |
| 5 | `1 MEC = 10^6` vs `10^8 umec` | **ANSWERED (independently)** | On-chain denom metadata: `umec` exponent 0, `MEC` exponent 8 → `10^8`. Measured: `1 MEC = 10^18 wei`. |
| 6 | Testnet explorer base URL + tx URL template | **PARTIALLY ANSWERED** | Base host `https://www.explorer-testnet.me/` responds; exact tx/address path is **unconfirmed** (see section 3). The product therefore renders no explorer links. |
| 7 | Deployment restrictions (contract size, precompiles, CREATE) | **ANSWERED (empirically)** | `forge create` (standard CREATE) deployed a 1,318 B runtime with no restriction observed. Other precompiles remain untested and unused. |
| 8 | Receipt behaviour and finality | **PARTIALLY ANSWERED (empirically)** | `eth_getTransactionReceipt` returned standard `status`/`blockNumber`/`gasUsed`/`logs` for our ME transactions. Confirmation depth is still a policy choice with no published network rule; the app stores the block number and treats a mined receipt + matching readback as `confirmed`. |
| 9 | Is ME ID binding required to deploy / for judging | **PARTIALLY ANSWERED** | The reply only describes the SDK read methods (`getMeIdByAddress`, `getMeIdBySubAccount`). It does **not** state that ME ID binding is required to deploy or to be judged. Treat binding as optional and do not claim otherwise. |
| 10 | Anything else for HARBOR submissions | **ANSWERED (scope)** | A RollApp is not required if at least one core feature runs on ME Hub. Our audit anchoring runs as an EVM contract on ME Hub, so no RollApp is planned. |

## 3. Remaining actions (ordered)

1. ~~Claim test MEC~~ **DONE 2026-12-15** (2 MEC observed on chain).
2. ~~Record the first deployment and the first anchor~~ **DONE 2026-12-15**:
   contract `0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78`, deploy tx
   `0x09435a…dc7f`, anchor tx `0xf5ec0e…32d7`, all read back from the chain and
   recorded in `docs/ME_NETWORK_NOTES.md`.
3. **Confirm the explorer transaction URL by hand.** Open the testnet explorer
   in a normal browser (not automation — it shows `Developer tool detected, page
   will be closed`) and check whether tx
   `0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7` renders.
   Only then may the dashboard show a link.

## 4. Optional short follow-up message

Only needed if the three open items above become a problem. Keep it short; do
not re-ask what is already answered.

> Subject: HARBOR 2026 — QuantTrust, 3 follow-ups after your 2026-12-15 reply
>
> Hello Meta Earth team,
>
> Thanks for the previous reply — it unblocked our connection setup. We are team
> `woodgatea` (QuantTrust, AI & Trust Infrastructure). Three small confirmations
> remain:
>
> 1. Which EVM hardfork does the testnet currently run (`paris` / `shanghai` /
>    `cancun`)? Is `PUSH0` supported? We compile with `solc 0.8.24` and
>    `evmVersion = "paris"`, so we just need to know whether that is accepted.
> 2. What is the exact transaction URL template on the testnet explorer, and
>    does it display EVM (not only Cosmos) transactions and contracts? We would
>    like to link our deployment for the judges.
> 3. How many confirmations should we treat as final on the testnet, and is
>    `eth_getTransactionReceipt` available with standard semantics? Is there a
>    scheduled testnet reset we should plan a redeployment for?
>
> Our test wallet (public addresses only): see section 5.
>
> Best regards,
> `<your name>` — team `woodgatea`, QuantTrust

## 5. Dedicated test wallet

Generated locally with `cast wallet new` on 2026-12-15 and stored **only** in the
git-ignored `backend/.env.testwallet` (mode `600`). Throwaway testnet-only key.

| Encoding | Value |
|---|---|
| `0x` (EVM) | `0xfb552F4F79802bef41BD4caba9A76Fb36a12EaA9` |
| `me1` (Hub) | `me1ld2j7nmesq477sdafj46nfm0kd4p964f7txkke` |

How the `me1` form was produced and checked:

- Implemented as plain Bech32 of the 20 address bytes with HRP `me`.
- Validated against the BIP-173 P2WPKH and P2WSH test vectors.
- The Hub REST API accepts our checksum: the derived address returns
  `account … not found`, while a single corrupted character returns
  `decoding bech32 failed: invalid checksum (expected 7txkke got 7txkkz)`. A
  wrong encoder cannot produce an address the node decodes.

Never send, paste, log, or commit the private key. Only these two public
addresses are shareable. Never use this key on mainnet.

## 6. Rules that still apply

- Send **public addresses only** — never a private key, mnemonic, or keystore.
- Do not ask for parameters we can verify ourselves; the faucet and the chain
  state already answer most of them, and verification is stronger than an email.
- Whatever the answer, record the source and the date in
  `docs/ME_NETWORK_NOTES.md`, and re-check any claim we rely on.
- Nothing that touches ME Network may be described as live until a real
  transaction is confirmed by readback and independently inspectable.
