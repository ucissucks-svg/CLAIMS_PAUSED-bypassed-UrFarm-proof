# Finding #199 — `PauseMask.CLAIMS_PAUSED` bypassed by `UFarmEscrow.withdraw` of settled redeem credits

## Mainnet-fork verification report (intent 8225)

**Gate verdict: WORKS ON MAINNET** — 6/6 Foundry tests pass against the live Ethereum-mainnet UFarm deployment
(fork block **26654955**, block hash `0x77a50ee38c720a82d842edf03a90f96a2e5a313cd42ad2681fc6eb9cc61e819a`, ts 1797569423).

| Field | Value |
|---|---|
| Finding | #199 (exploration node 8206; reported from intent 8175) |
| Vulnerability class | Contract-enforced pause-mask bypass (PauseMask.CLAIMS_PAUSED) |
| Severity | Medium — see justification below |
| Chain | Ethereum mainnet (chain id 1) |
| Fork block | 26654955 |
| PoC | `UFarm/foundry/poc/Intent8225ClaimsPausedEscrowForkPoC.t.sol` (6 tests, 6 passed) |
| Test command | `forge test --fork-url https://ethereum-rpc.publicnode.com --fork-block-number 26654955 --match-path foundry/poc/Intent8225ClaimsPausedEscrowForkPoC.t.sol -vv` |
| Proof basis | executed-live (mainnet-fork state, real deployed contracts) |
| Verdict | **WORKS ON MAINNET** (only operator action simulated: a real CORE_PAUSE_MANAGER sets `globalPauseMask = 1<<3`) |

---

## 1. Summary

`PauseMask.CLAIMS_PAUSED` (`1 << 3`) is checked only on the vault claim entry point
(`VaultLifecycleModule._claimRedeemAssets`, line 760), which reverts `FlowPaused()` while the bit is set.
However, when a redeem is settled the payout is already credited to the beneficiary's ledger inside
`UFarmEscrow` with `lockedTill = 0` (`_tryCreditRedeemToEscrow` → `creditFrom(asset, vault, owner, assets, 0)`).
`UFarmEscrow.withdraw` (and its `_checkNotPaused`) only tests `FULL_PROTOCOL_PAUSE` and
`ESCROW_OPERATIONS_PAUSED`, never `CLAIMS_PAUSED`. A beneficiary can therefore bypass a set
`CLAIMS_PAUSED` bit and pull the entire settled redeem credit straight from the escrow contract.
On the live mainnet deployment the precondition exists right now: a real settled redeem credit
(69473 USDC of 69473, `lockedTill = 0`) is sitting in `UFarmEscrow` for vault 
`0xd1c832c2d565D00243ec36B2fB8AFd0889d59335`, beneficiary `0xE53A646A7AEf9A2247f22CB9FE7FafBA34a7b954`.
With the pause bit set on a fork by the real `CORE_PAUSE_MANAGER` holder `0xA37060f6…`, the vault
`redeem()` call reverts `FlowPaused()` while the escrow `withdraw()` pays the beneficiary in full:
**69473 of 69473 USDC (100%) paid under CLAIMS_PAUSED**. A second live candidate (vault
`0x406A69A4…`, USDT 7232058) is bypassed the same way.

## 2. Severity + justification

**Medium.**

- The `CLAIMS_PAUSED` bit is a contract-enforced emergency control: while set, the vault's claim
  functions must not complete. The PoC shows the control fails for the exact asset payout it is
  meant to freeze (100% of a settled redeem credit), through a second, unguarded path to the same
  claimable assets.
- It is not High/Critical: (a) it requires the operator to have set the `CLAIMS_PAUSED` bit
  (currently `globalPauseMask == 0` on mainnet — an operator/configuration precondition), and
  (b) the payer is `UFarmEscrow` and the recipient must be the beneficiary of its own ledger
  credit (msg.sender bound to the ledger entry), so no third-party funds can be taken: the effect
  is "a paused claim still completes", not theft.
- Expected blame: only the paused-claim restriction is bypassed; the redeemed assets are the
  beneficiary's own. (Program-rule qualification is being screened separately — intent 8212;
  this report is the mainnet-verification gate.)

## 3. Affected deployment (verified on-chain)

### 3.1 Addresses and version

Deployment: Ethereum mainnet, UFarm core proxy created at block 25709167, escrow proxy at 25709217.

| Contract | Address | Verification at fork block 26654955 |
|---|---|---|
| UFarmCore (proxy) | `0xDEF157b807e372a86728F6C28c93fc851A01e4ca` | EIP-1967 impl slot → `0xc32dc244B38da84a3fCf7fd2486Ec2dE58077753`; 163-byte proxy |
| UFarmCore (impl) | `0xc32dc244B38da84a3fCf7fd2486Ec2dE58077753` | 15771 B, keccak `0x1104aa50…4042b948`; matches local b19a6511 build (mod metadata) |
| UFarmEscrow (proxy) | `0xd65538aEf5d13068a34Ab22FB9519889fe164C28` | EIP-1967 impl slot → `0x94CA742C8ea23D2B1D50E6b27699D2d83dF2d965`; 163-byte proxy |
| UFarmEscrow (impl) | `0x94CA742C8ea23D2B1D50E6b27699D2d83dF2d965` | 5223 B, keccak `0x458b66e01bdc0bb672dbce255668e2198d0485c458078e6af3c35473e5b55b1f`; matches local b19a6511 build (mod metadata) |
| UFarmVault beacon | `0xD115997225fcC934414E584d7F58fde11325aA21` | `implementation()` → `0x537D75f9f9BFee1F39dCBdf005A20663E892a88e` |
| UFarmVault (impl) | `0x537D75f9f9BFee1F39dCBdf005A20663E892a88e` | 12696 B, keccak `0x4eb859686de81dbfa1531f784c3d1f0db8a260af825f5f2969cccffa2f14d96d`; matches local b19a6511 build |
| VaultLifecycleModule | `0x093702D70e62Bc90075ad363C6979Ae2D246080C` | 19544 B, keccak `0x3500633ef07c6bc423d629993986383d28cc0bede331d92b01c38a9affeb7654`; matches local b19a6511 build |
| USDC | `0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48` | asset of primary vault |
| USDT | `0xdAC17F958D2ee523a2206206994597C13D831ec7` | asset of secondary candidate |

Version evidence: the bytecode comparison in `i8194/bytecode_verify.json` (same deployment discovered in
fact 8199, i8214 report §3) shows the UFarmCore impl, UFarmEscrow impl, UFarmVault impl and
VaultLifecycleModule runtime bytecode match the local build of
`UFarmDigital/UFarm-EVM-Contracts` commit **b19a6511** (solc 0.8.23, on-chain `082300` metadata)
except for the build metadata hash (`diffs_all_in_metadata=true`). The same impl addresses are
still installed at fork block 26654955 (slots read above; code hashes recorded in
`evidence_onchain.json`). No version mismatch for the contracts involved in #199.

(Note: the only live impl that deviates from b19a6511 is the ArbitraryAdapterGuard impl
`0x4892384…`, irrelevant to #199.)

### 3.2 Txs / state evidence

- **RedeemSettled** (creates the claimable redeem bucket): block **26452039**
  (hash `0x0ad166ac1b6dd64c9f3e77d04b6e4a423562c981d410677eafb5d23ab7471b3a`),
  tx `0xac518aa640171b9e67ca742c7792daba832f73563b582d28ce3e4968e67107ef`
  (an oracle NAV callback tx to QuexCore 0x97076a3c…, `RequestFulfilled(339)`, `OracleNAVReceived(nav=74534000000000000)`):
  - `RedeemSettled(owner=0xE53A646A7AEf9A2247f22CB9FE7FafBA34a7b954, asset=USDC, shares=72142307523464691, assets=69473)`
  - `EscrowCredited(vault=0xd1c832c2d565D00243ec36B2fB8AFd0889d59335, asset=USDC, beneficiary=0xE53A646A7AEf9A2247f22CB9FE7FafBA34a7b954, amount=69473, lockedTill=0)`
- **Live state read at fork block 26654955** (eth_call, see `state_scan.json`):
  - `UFarmCore.globalPauseMask()` = **0** (the pause bit is NOT currently set on mainnet — this is the
    operator precondition that the fork PoC sets via the real pause manager)
  - `UFarmCore.escrow()` = `0xd65538aEf5d13068a34Ab22FB9519889fe164C28`
  - `UFarmCore.permissionMask(0xA37060f68ffb503172827Eb7b925a7611165A007)` =
    `14474011154664524427946373126085988481658748083205070504932198000989141205009`
    = `2^253 | 0x11` → MEMBER | CORE_CURATOR_REGISTRAR | CORE_PAUSE_MANAGER (real pause-manager holder)
  - vault `0xd1c832c2…`: `asset()` = USDC, `status()` = 0 (Active), `isInvalidPrice()` = false,
    `claimableRedeemRequest(0, 0xE53A…)` = **72142307523464691** (shares), `pendingRedeemRequest` = 0,
    `settlementAllowedAt` = 1795126895 (< fork ts 1797569423)
  - `UFarmEscrow.balanceOf(0xd1c832c2…, USDC, 0xE53A…)` = **(amount 69473, lockedTill 0)**
  - `USDC.balanceOf(UFarmEscrow)` = 4827222 (6 dp); `USDT.balanceOf(UFarmEscrow)` = 8482058 (6 dp)
- **Second live candidate** (same finding, custom-asset USDT redeem):
  - vault `0x406A69A47575ccf29444B7ff84d0189DeCbaA924`, beneficiary
    `0xfD98422fa15FFDa7513F9d17bed099Ffb74Ce0A0`, asset USDT
  - `RedeemSettled` block **26454633**, tx
    `0x386fdaf63f08e0a34d7aca87037c03c30ee36cc215519b5a8999759c5d5c5afc`
    (shares 5721485213216665306, assets 7232058 USDT)
  - live: `claimableRedeemRequest(0, 0xfD98…)` = 5721485213216665306,
    escrow ledger = (8482058 USDT, lockedTill 1795761155 < fork ts), of which 7232058 is the settled redeem
    credit (escrow ledger also holds 1,250,000 USDT of other credit for this beneficiary).
    `pendingDepositRequest`/`claimableDepositRequest` = 0.

## 4. Root cause (contract/function/file:line)

1. `contracts/libraries/PauseMask.sol:9` — `CLAIMS_PAUSED = 1 << 3` (the emergency bit).
2. `contracts/vault/modules/VaultLifecycleModule.sol:759-760` — `_claimRedeemAssets` starts with
   `VaultGuards.checkNotPaused(PauseMask.CLAIMS_PAUSED)`; this is the ONLY place the claims pause is enforced.
3. `contracts/vault/modules/VaultLifecycleModule.sol:965-977` — `_tryCreditRedeemToEscrow`
   credits the beneficiary's escrow ledger with `creditFrom(asset, vault, owner, assets, 0)` (lockedTill = 0)
   during settlement (`_settlePendingRedeems`).
4. `contracts/escrow/UFarmEscrow.sol:125-145` — `withdraw(vault, asset, amount, to)` lets the
   beneficiary (`msg.sender` is the ledger beneficiary) pull unlocked credits; it calls
   `_checkNotPaused()` at line 126.
5. `contracts/escrow/UFarmEscrow.sol:186-193` — `_checkNotPaused()` tests only
   `PauseMask.FULL_PROTOCOL_PAUSE` and `PauseMask.ESCROW_OPERATIONS_PAUSED` on `globalPauseMask`;
   it never consults `CLAIMS_PAUSED`.
6. `contracts/libraries/VaultGuards.sol:15-21,24-26` — `isPaused(specificBit)` / `checkNotPaused`
   implement the vault-side guard (`globalPauseMask` bit or any curator pause mask), reverting `FlowPaused()`.

Because settlement already credited the unlocked escrow balance, and `UFarmEscrow` only gates on
its own two pause bits, a beneficiary gets paid through `withdraw` while `CLAIMS_PAUSED` is set and the
vault's `redeem()` reverts.

## 5. Step-by-step runnable PoC

Work dir: `/home/kali/ARTEX/data/tasks/19/i8225`.

```bash
cd /home/kali/ARTEX/data/tasks/19/i8225/UFarm
forge test --fork-url https://ethereum-rpc.publicnode.com \
  --fork-block-number 26654955 \
  --match-path foundry/poc/Intent8225ClaimsPausedEscrowForkPoC.t.sol -vv
```

Test file: `foundry/poc/Intent8225ClaimsPausedEscrowForkPoC.t.sol` (included in this work dir).
Each test forks live mainnet state at block 26654955; the only simulated action is
`vm.prank(0xA37060f68ffb503172827Eb7b925a7611165A007)` (a real CORE_PAUSE_MANAGER holder) calling
`core.setGlobalPauseMask(1 << 3)`.

| # | Test | What it proves |
|---|---|---|
| 01 | `test_Intent8225_01_live_state_preconditions` | live state: globalPauseMask=0, escrow pointer, vault Active, claimableRedeemRequest=72142307523464691, escrow ledger (69473, lockedTill 0), pause manager mask = MEMBER|CORE_PAUSE_MANAGER |
| 02 | `test_Intent8225_02_unpaused_vault_redeem_claim_succeeds_baseline` | without pause, `vault.redeem` pays exactly 69473 USDC and clears claimableRedeem → the credit is genuine |
| 03 | `test_Intent8225_03_claims_paused_vault_redeem_reverts_FlowPaused` | with real pause manager setting 1<<3, byte-identical call `redeem(0,owner,owner)` reverts `FlowPaused()` |
| 04 | `test_Intent8225_04_claims_paused_escrow_withdraw_pays_settled_redeem` | **bypass**: with 1<<3 still set, `escrow.withdraw(vault, USDC, 69473, owner)` by the beneficiary pays 69473 USDC; escrow ledger 0; claimableRedeem state untouched; pause bit still set |
| 05 | `test_Intent8225_05_escrow_operations_paused_blocks_withdraw_control` | negative control: setting ESCROW_OPERATIONS_PAUSED (1<<10) does make `escrow.withdraw` revert `Unauthorized(address)` — proving `CLAIMS_PAUSED` is simply not consulted by the escrow path |
| 06 | `test_Intent8225_06_second_live_candidate_usdt_also_bypassed` | second live settled redeem (vault 0x406A…, USDT 7232058): `redeem` reverts FlowPaused, `escrow.withdraw` pays 7232058 USDT |

### Observed output (verbatim, `forge_test_output.txt`)

```
Ran 6 tests for foundry/poc/Intent8225ClaimsPausedEscrowForkPoC.t.sol:Intent8225ClaimsPausedEscrowForkPoC
[PASS] test_Intent8225_01_live_state_preconditions() (gas: 122710)
Logs:
  escrow ledger amount (USDC 6dp): 69473
  escrow ledger lockedTill: 0
  PAUSE_MANAGER permissionMask: 14474011154664524427946373126085988481658748083205070504932198000989141205009
[PASS] test_Intent8225_02_unpaused_vault_redeem_claim_succeeds_baseline() (gas: 201259)
Logs:
  released by vault.redeem: 69473
[PASS] test_Intent8225_03_claims_paused_vault_redeem_reverts_FlowPaused() (gas: 135343)
Logs:
  vault.redeem revert: FlowPaused()
[PASS] test_Intent8225_04_claims_paused_escrow_withdraw_pays_settled_redeem() (gas: 212439)
Logs:
  beneficiary USDC delta under CLAIMS_PAUSED: 69473
  share of settled redeem paid out (basis points): 10000
  claimed assets: 69473
[PASS] test_Intent8225_05_escrow_operations_paused_blocks_withdraw_control() (gas: 114817)
Logs:
  escrow.withdraw revert: Unauthorized(address)
[PASS] test_Intent8225_06_second_live_candidate_usdt_also_bypassed() (gas: 267794)
Logs:
  vault2 escrow ledger amount (USDT 6dp): 8482058
  vault2 escrow ledger lockedTill: 1795761155
  beneficiary2 USDT delta under CLAIMS_PAUSED: 7232058

Suite result: ok. 6 passed; 0 failed; 0 skipped
```

## 6. Impact (measured)

- Under `globalPauseMask = 1<<3` (CLAIMS_PAUSED, set by the real CORE_PAUSE_MANAGER holder via the
  authorized setter `core.setGlobalPauseMask`), the vault's claim entry point `redeem()` reverts
  `FlowPaused()`, yet the beneficiary receives the full settled redeem credit from `UFarmEscrow`:
  **69473 of 69473 USDC = 100%** (basis points 10000), ledger drained 69473 → 0, while the vault's
  `claimableRedeemRequest` state is left untouched (still 72142307523464691 shares).
- Second live candidate: **7232058 of 7232058 USDT = 100%** paid under the same pause.
- The bypass is available to any unprivileged beneficiary of a settled redeem (no role needed —
  `escrow.withdraw` only requires `msg.sender` to be the ledger's beneficiary). Precondition: a
  settled redeem credit exists (true on mainnet now, both candidates) and the operator has set
  `CLAIMS_PAUSED` (currently 0).
- No third-party funds are taken: the beneficiary withdraws its own ledger credit. This is a
  pause-enforcement bypass, not theft.

## 7. Evidence files

| File | Content |
|---|---|
| `UFarm/foundry/poc/Intent8225ClaimsPausedEscrowForkPoC.t.sol` | The 6-test mainnet-fork PoC |
| `forge_test_output.txt` | Full forge output (6/6 pass) |
| `state_scan.json` | All eth_call state reads at block 26654955 (claimableRedeem, escrow ledger, pause masks, permissionMask, balances) |
| `evidence_onchain.json` | fork/settle block hashes, code sizes+keccak for impls/proxies at block 26654955 |
| `checkpoint.json` | Compact summary of the verdict + addresses + numbers |
| `/home/kali/ARTEX/data/tasks/19/i8194/bytecode_verify.json` | b19a6511 build vs deployed bytecode match (metadata-only diff) |
| `/home/kali/ARTEX/data/tasks/19/i8214/MAINNET_DEPLOYMENT_REPORT.md` | Deployment discovery evidence pack (addresses, block 25709167/25709217, impls) |

## 8. Recommended fix

Make the escrow payout path honour the claims pause for settled-redeem credits, or keep the two
pause domains consistent:

- Option A: in `UFarmEscrow.withdraw`, when the ledger credit originates from a redeem settlement
  (or unconditionally, as `withdraw` exists to pay claims), also revert when
  `globalPauseMask` has `CLAIMS_PAUSED` set (i.e. add `CLAIMS_PAUSED` to `_checkNotPaused`, or
  add a claim-flow-specific escrow entry point guarded by the vault's `CLAIMS_PAUSED`).
- Option B: route the settled-redeem payout through the vault (single guarded claim entry point)
  and give the escrow ledger no direct claim path outside the vault's pause-gated claim.
- Option C (minimum): treat `CLAIMS_PAUSED` as an escalation of `ESCROW_OPERATIONS_PAUSED` in
  `UFarmEscrow._checkNotPaused` (document that the claims pause also freezes escrow redemption
  payouts).
- Add a regression test: with `globalPauseMask = 1<<3`, both `vault.redeem` AND
  `escrow.withdraw` of a settled redeem credit must revert; `escrow.withdraw` of a non-claim
  deposit refund (if any) semantics to be decided.

## 9. Adversarial gate notes (why this is not refuted)

- **Reachability**: a live settled redeem credit exists on mainnet now (block 26452039 tx
  `0xac518a…`, beneficiary `0xE53A…`, escrow ledger 69473 USDC lockedTill 0); the beneficiary
  path needs no role (`msg.sender` == ledger beneficiary) — verified by the fork test.
- **Preconditions**: operator set `CLAIMS_PAUSED` (currently 0). The fork PoC simulates this with
  `vm.prank` of a real CORE_PAUSE_MANAGER holder (`0xA37060f6…`, mask verified on-chain). The
  finding is about a pause state, so this is the finding's defining precondition, not an
  unrealistic attacker starting position; the gate verdict is "works on mainnet" with the
  precondition stated honestly.
- **Downstream controls**: none between the trigger and the payout — `UFarmEscrow.withdraw`
  only checks `FULL_PROTOCOL_PAUSE`/`ESCROW_OPERATIONS_PAUSED` (negative control test 05 shows
  the escrow path is otherwise pausable, so this is not "the escrow path is by design unguarded").
- **Scope**: in-scope production Solidity under `contracts/` (UFarmEscrow.sol,
  VaultLifecycleModule.sol, PauseMask.sol); deployed bytecode matches b19a6511.
- **Simpler explanation**: `ESCROW_OPERATIONS_PAUSED` is a separate bit; but a claims pause that
  does not stop the payout of the very claim it freezes is an inconsistent enforcement boundary.
  The counterargument ("escrow operations are a separately pausable flow and ARCHITECTURE.md
  documents direct beneficiary escrow withdrawal") is acknowledged in finding #199 and is the
  reason severity is Medium; the bypass of the specific `CLAIMS_PAUSED` restriction is real.
- **Duplicate check**: finding #199 / node 8206 already covers exactly this root cause, endpoint
  (`UFarmEscrow.withdraw`) and parameter (`CLAIMS_PAUSED`); this run extends its evidence with
  the mainnet-fork verification and does not register a duplicate finding.

## 10. Verdict

**WORKS ON MAINNET** — with the operator precondition that a CORE_PAUSE_MANAGER sets
`globalPauseMask = 1<<3` (the pause bit; live value is 0 at fork block 26654955). On a fork of live
Ethereum mainnet state: `vault.redeem()` reverts `FlowPaused()`, `UFarmEscrow.withdraw()` pays the
beneficiary **69473 of 69473 USDC** (100% of the live settled redeem credit; second live
candidate 7232058 of 7232058 USDT). Deployed escrow / vault / lifecycle bytecode matches
UFarm-EVM-Contracts commit b19a6511 (no version mismatch).
