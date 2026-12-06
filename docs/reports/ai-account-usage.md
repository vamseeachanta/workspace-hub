# AI account usage (fleet)

Generated 2026-12-06T01:14:42+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-owner` (90.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, gpu-claw
- **codex**: `codex-professional` (64.0% weekly headroom) on ace-win-1 -- within 15 pts of codex-owner: stay on whichever host you are on

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 10% | 90% | 2026-12-12T14:00:00.460579+00:00 | ace-win-2 | oauth-api | ok | 2026-12-06T01:13:57+00:00 |
| claude-professional | claude | colleague |  | 44% | 56% | 2026-12-12T08:00:00.491694+00:00 | ace-win-1 | oauth-api | ok | 2026-12-06T01:14:33+00:00 |
| codex-owner | codex | owner |  | 40% | 60% | 2026-12-12T08:50:35+00:00 | fleet-collector | app-server-live | ok | 2026-12-06T01:14:39+00:00 |
| codex-professional | codex | colleague |  | 36% | 64% | 2026-12-12T19:52:36+00:00 | ace-win-1 | app-server-live | ok | 2026-12-06T01:14:33+00:00 |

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
