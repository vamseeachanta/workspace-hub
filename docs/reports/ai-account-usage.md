# AI account usage (fleet)

Generated 2026-12-01T21:13:55+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-owner` (5.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, gpu-claw -- every claude account is below 10% weekly headroom; defer marathons
- **codex**: `codex-professional` (82.0% weekly headroom) on ace-win-1

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 95% | 5% | 2026-12-05T14:00:00.500203+00:00 | ace-win-2 | oauth-api | ok | 2026-12-01T21:13:41+00:00 |
| claude-professional | claude | colleague |  |  |  |  |  | unavailable | not-reported | 2026-12-01T21:13:45+00:00 |
| codex-owner | codex | owner |  | 100% | 0% | 2026-12-03T18:41:43+00:00 | ace-win-2 | app-server-live | ok | 2026-12-01T21:13:52+00:00 |
| codex-professional | codex | colleague |  | 18% | 82% | 2026-12-08T00:44:16+00:00 | ace-win-1 | app-server-live | ok | 2026-12-01T21:13:45+00:00 |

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

- ace-win-1: claude fingerprint 78d7e174f2d1 differs from claude-professional (c0c130b8018b)
