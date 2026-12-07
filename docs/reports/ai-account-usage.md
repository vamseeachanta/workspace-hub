# AI account usage (fleet)

Generated 2026-12-07T03:13:57+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-owner` (83.0% weekly headroom) on ace-linux-1, ace-linux-2, gpu-claw
- **codex**: `codex-professional` (59.0% weekly headroom) on ace-win-1

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 17% | 83% | 2026-12-12T14:00:00.816376+00:00 | gpu-claw | oauth-api | ok | 2026-12-07T03:13:39+00:00 |
| claude-professional | claude | colleague |  | 79% | 21% | 2026-12-12T07:59:59.785428+00:00 | ace-win-1 | oauth-api | ok | 2026-12-07T03:13:47+00:00 |
| codex-owner | codex | owner |  | 92% | 8% | 2026-12-12T08:50:35+00:00 | fleet-collector | app-server-live | ok | 2026-12-07T03:13:53+00:00 |
| codex-professional | codex | colleague |  | 41% | 59% | 2026-12-12T19:52:36+00:00 | ace-win-1 | app-server-live | ok | 2026-12-07T03:13:47+00:00 |

## Hosts

| host | reachable | claude | codex | note |
|---|---|---|---|---|
| ace-linux-1 | yes | claude-owner | codex-owner |  |
| ace-linux-2 | yes | claude-owner | codex-owner |  |
| gpu-claw | yes | claude-owner | codex-owner |  |
| ace-win-2 | no | claude-owner | codex-owner | exit 255 |
| ace-win-1 | yes | claude-professional | codex-professional |  |
| fleet-collector | yes |  | codex-owner | claude: credentials file has no accessToken |
