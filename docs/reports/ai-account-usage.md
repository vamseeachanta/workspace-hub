# AI account usage (fleet)

Generated 2026-12-05T07:14:23+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-owner` (15.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, gpu-claw -- within 15 pts of claude-professional: stay on whichever host you are on
- **codex**: `codex-owner` (63.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, fleet-collector, gpu-claw

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 85% | 15% | 2026-12-05T14:00:00.476790+00:00 | ace-win-2 | oauth-api | ok | 2026-12-05T07:14:10+00:00 |
| claude-professional | claude | colleague |  | 99% | 1% | 2026-12-05T08:00:00.338150+00:00 | ace-win-1 | oauth-api | ok | 2026-12-05T07:14:14+00:00 |
| codex-owner | codex | owner |  | 37% | 63% | 2026-12-12T03:06:42+00:00 | fleet-collector | app-server-live | ok | 2026-12-05T07:14:19+00:00 |
| codex-professional | codex | colleague |  | 98% | 2% | 2026-12-10T07:29:33+00:00 | ace-win-1 | app-server-live | ok | 2026-12-05T07:14:14+00:00 |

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
