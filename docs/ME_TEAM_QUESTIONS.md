# Questions to send the Meta Earth team

Purpose: unblock the ME Network integration gate (`docs/ME_NETWORK_NOTES.md`
§"Integration gate"). Every item below is something we could not confirm from
public docs and must not guess.

Status: **not yet sent.** Update this file with the reply date and the answers,
then move confirmed values into `docs/ME_NETWORK_NOTES.md`.

---

## 1. Prepare a dedicated test wallet first

Do **not** use a personal or main wallet. Generate a throwaway testnet key
locally and store it only in your password manager plus an untracked `.env`:

```sh
cast wallet new
# Address:     0x....
# Private key: 0x....   <-- never commit, never paste into chat, never send to anyone
```

`.env` is already git-ignored (`.env`, `.env.*`). Never put the private key in
source, logs, screenshots, or a message to the ME team.

The same key has two address encodings (Ethermint: one secp256k1 account, two
views):

- `0x...` — EVM/JSON-RPC view (what Foundry, web3.py, explorers use).
- `me1...` — Cosmos/Bech32 view (what a Hub-side faucet usually expects).

Derive the `me1` form with the Meta Earth JS SDK
(`convert0xToMeAddress`, documented in
[ME JS SDK](https://docs.mec.me/docs/development-guides/developer-guide/js-sdk)),
or simply send the `0x` address and ask the team to convert — they own both
layers, so this is trivial for them.

**Provide both addresses in the message** so a faucet operator can use whichever
their tooling expects.

---

## 2. Message to send (copy as-is)

> Subject: HARBOR 2026 — QuantTrust testnet access + EVM parameter confirmation
>
> Hello Meta Earth team,
>
> We are team `woodgatea`, building **QuantTrust** for HARBOR 2026 (AI & Trust
> Infrastructure track). QuantTrust registers AI agent identities, enforces
> scoped owner-granted permissions in the backend, and anchors a SHA-256 digest
> of each audit report on ME Network so a third party can verify integrity.
>
> We have already read the JS SDK documentation and probed the public testnet
> read-only. Before we deploy anything we need a few confirmations, because we
> do not want to guess network parameters.
>
> **What we observed ourselves (please correct us if this is wrong):**
>
> - Testnet EVM JSON-RPC: `http://118.175.0.249:8545`
> - `eth_chainId` returns `400`
> - The EVM runs on Ethermint (`ethermint.evm.v1`, `ethermint.feemarket.v1`)
>   with an EIP-1559 fee market; `eth_gasPrice` returned `7` wei
> - A `0x` account and its `me1` Bech32 account are the same secp256k1 key
>
> **Questions:**
>
> 1. **Endpoint.** Is `http://118.175.0.249:8545` the supported public testnet
>    EVM RPC, or should we use a different host / an API key? Is it stable
>    enough for a demo, and are there rate limits we should respect?
> 2. **Chain ID.** `eth_chainId` returns `400`. Some of your published material
>    and SDK references mention `2404`. Which numeric chain ID must we use in
>    EIP-155 / EIP-1559 transaction signing against this testnet? Is `400`
>    correct for the current testnet and `2404` for a different network?
> 3. **EVM revision / compiler.** Which `evmVersion` does the network accept
>    (`paris`, `shanghai`, `cancun`)? Specifically, is the `PUSH0` opcode
>    supported? We currently target `solc 0.8.24` with `evmVersion = "paris"`
>    to stay conservative, and would like to know if that is required or overly
>    conservative.
> 4. **Test tokens.** Is there a self-service faucet for testnet MEC? If not,
>    could you send test MEC to the address below? We need enough to deploy one
>    small contract (≈1.3 KB runtime) and send roughly 100 anchor
>    transactions — a small amount should be more than enough.
>    - `me1...` (Hub address): `<FILL IN>`
>    - `0x...` (EVM address, same key): `<FILL IN>`
> 5. **Denomination.** Your docs conflict: one page states `1 MEC = 10^8 umec`,
>    another states `10^6`. Which is correct for the current testnet? We need
>    this to display gas and balance values accurately.
> 6. **Explorer.** What is the current testnet explorer base URL and the exact
>    transaction URL template (e.g. `/tx/<hash>`)? Do you support publishing
>    verified contract source, and if so which verifier / API key / Foundry
>    verify command should we use? We only want to show explorer links we can
>    actually open.
> 7. **Deployment restrictions.** Are there any restrictions on deploying
>    contracts to the testnet EVM (permissioned deployment, contract size
>    limits, non-standard precompiles, deprecated opcodes)? Is `CREATE` /
>    standard `CREATE`-based Foundry deployment supported?
> 8. **Receipts and finality.** Does `eth_getTransactionReceipt` behave like a
>    standard EVM node (status, logs, block number)? How many confirmations
>    should we treat as final, and should we expect reorgs on this testnet? Is
>    there a testnet reset schedule we should plan for (contract would be
>    redeployed)?
> 9. **ME ID binding.** Is binding an ME ID to the deploying account
>    (`bindSubAccount` or similar) **required** to deploy a contract or to use
>    the testnet EVM, or is it optional for a dApp? Does HARBOR judging require
>    the deployed contract to be linked to a verified ME ID?
> 10. **Anything else** we should know for a HARBOR 2026 submission that
>     interacts with the testnet (registration, allowlisting, telemetry,
>     expected usage limits)?
>
> Thank you — a short answer to each numbered item is plenty. We will record the
> confirmed values with your answer and link them in our submission.
>
> Best regards,
> `<your name>` — team `woodgatea`, QuantTrust

---

## 3. 中文要点

- **不要只问测试币。** 币只是最后一环；参数没确认就算拿到币也部署不了。上面 10 条打包一次问完，效率最高。
- **地址给两个**：`me1...`（Hub 侧 faucet 用的）和 `0x...`（EVM 侧）。它们是同一把密钥的两种编码，不是两个账户。
- **绝不发送**：私钥、助记词、keystore 文件。只发公钥地址。
- **钱包专用**：`cast wallet new` 生成一次性测试钱包，私钥只存密码管理器 + 本地未跟踪 `.env`。
- 第 2 条（`400` vs `2404`）和第 8 条（finality）是**我们无法自查**的，最容易被忽略，务必问到。

---

## 4. 收到回复后

1. 在 `docs/ME_NETWORK_NOTES.md` 的验证表里，把对应行从 `TBD` 改为
   `CONFIRMED`，补上"回答来源（邮件/群聊）+ 日期"。
2. 若 `evmVersion` 与我们的 `paris` 不同，同步更新
   `contracts/foundry.toml` 并重跑 `forge test`。
3. 若 chain ID 与 `QT_EVM_CHAIN_ID` 不同，更新 `.env`，并重跑适配器冒烟
   （`scripts/check_me_testnet.py`）。
4. 拿到测试币后先做一笔**最小测试转账**，验证 web3.py EOA 签名在 Ethermint
   `ethsecp256k1` 下可用（`ME_NETWORK_NOTES.md` 中该行目前是 `TBD`），
   再写合约部署逻辑。
