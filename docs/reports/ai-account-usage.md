# AI account usage (fleet)

Generated 2026-12-06T08:14:00+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-owner` (87.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, gpu-claw
- **codex**: `codex-professional` (60.0% weekly headroom) on ace-win-1

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 13% | 87% | 2026-12-12T13:59:59.994251+00:00 | ace-win-2 | oauth-api | ok | 2026-12-06T08:13:38+00:00 |
| claude-professional | claude | colleague |  | 68% | 32% | 2026-12-12T07:59:59.597464+00:00 | ace-win-1 | oauth-api | ok | 2026-12-06T08:13:52+00:00 |
| codex-owner | codex | owner |  | 80% | 20% | 2026-12-12T08:50:35+00:00 | fleet-collector | app-server-live | ok | 2026-12-06T08:13:56+00:00 |
| codex-professional | codex | colleague |  | 40% | 60% | 2026-12-12T19:52:36+00:00 | ace-win-1 | app-server-live | ok | 2026-12-06T08:13:52+00:00 |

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
