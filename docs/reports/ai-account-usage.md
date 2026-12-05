# AI account usage (fleet)

Generated 2026-12-05T13:17:15+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-professional` (99.0% weekly headroom) on ace-win-1
- **codex**: `codex-owner` (88.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, fleet-collector, gpu-claw

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 95% | 5% | 2026-12-05T14:00:00.056145+00:00 | ace-win-2 | oauth-api | ok | 2026-12-05T13:17:02+00:00 |
| claude-professional | claude | colleague |  | 1% | 99% | 2026-12-12T08:00:00.221657+00:00 | ace-win-1 | oauth-api | ok | 2026-12-05T13:17:07+00:00 |
| codex-owner | codex | owner |  | 12% | 88% | 2026-12-12T08:50:35+00:00 | fleet-collector | app-server-live | ok | 2026-12-05T13:17:12+00:00 |
| codex-professional | codex | colleague |  | 98% | 2% | 2026-12-10T07:29:33+00:00 | ace-win-1 | app-server-live | ok | 2026-12-05T13:17:07+00:00 |

## Hosts

| host | reachable | claude | codex | note |
|---|---|---|---|---|
| ace-linux-1 | yes | claude-owner | codex-owner |  |
| ace-linux-2 | yes | claude-owner | codex-owner |  |
| gpu-claw | yes | claude-owner | codex-owner |  |
| ace-win-2 | yes | claude-owner | codex-owner |  |
| ace-win-1 | yes | claude-professional | codex-professional |  |
| fleet-collector | yes |  | codex-owner | claude: credentials file has no accessToken |

## Warnings

- ace-win-2: codex fingerprint c0c130b8018b differs from codex-owner (78d7e174f2d1)
