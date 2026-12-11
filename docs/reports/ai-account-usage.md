# AI account usage (fleet)

Generated 2026-12-11T17:14:07+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-owner` (22.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, gpu-claw -- within 15 pts of claude-professional: stay on whichever host you are on
- **codex**: `codex-professional` (58.0% weekly headroom) on ace-win-1

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 78% | 22% | 2026-12-12T14:00:00.193240+00:00 | ace-win-2 | oauth-api | ok | 2026-12-11T17:13:41+00:00 |
| claude-professional | claude | colleague |  | 83% | 17% | 2026-12-12T08:00:00.376062+00:00 | ace-win-1 | oauth-api | ok | 2026-12-11T17:13:56+00:00 |
| codex-owner | codex | owner |  | 100% | 0% | 2026-12-12T08:50:35+00:00 | fleet-collector | app-server-live | ok | 2026-12-11T17:14:01+00:00 |
| codex-professional | codex | colleague |  | 42% | 58% | 2026-12-12T19:52:36+00:00 | ace-win-1 | app-server-live | ok | 2026-12-11T17:13:56+00:00 |

## Hosts

| host | reachable | claude | codex | note |
|---|---|---|---|---|
| ace-linux-1 | yes | claude-owner | codex-owner |  |
| ace-linux-2 | yes | claude-owner | codex-owner |  |
| gpu-claw | yes | claude-owner | codex-owner |  |
| ace-win-2 | yes | claude-owner | codex-owner | codex: no live app-server answer and no session log with rate_limits |
| ace-win-1 | yes | claude-professional | codex-professional |  |
| fleet-collector | yes |  | codex-owner | claude: credentials file has no accessToken |

## Warnings

- ace-win-2: codex fingerprint c0c130b8018b differs from codex-owner (78d7e174f2d1)
