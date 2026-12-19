# AI account usage (fleet)

Generated 2026-12-19T05:14:03+00:00 by fleet-collector collect_account_usage_fleet. Percentages are USED; headroom = 100 - weekly used. Source of truth: `config/ai-tools/account-usage-latest.json`.

## Recommendation

- **claude**: `claude-owner` (31.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, gpu-claw
- **codex**: `codex-owner` (100.0% weekly headroom) on ace-linux-1, ace-linux-2, ace-win-2, fleet-collector, gpu-claw

## Accounts

| account | provider | holder | 5h used | week used | headroom | resets | sampled on | source | status | probed at |
|---|---|---|---|---|---|---|---|---|---|---|
| claude-owner | claude | owner |  | 69% | 31% | 2026-12-19T14:00:00+00:00 | ace-win-2 | oauth-api | ok | 2026-12-19T05:13:53+00:00 |
| claude-professional | claude | colleague |  |  |  |  |  | unavailable | unreachable | 2026-12-19T05:13:56+00:00 |
| codex-owner | codex | owner |  | 0% | 100% | 2026-12-26T04:52:21+00:00 | fleet-collector | app-server-live | ok | 2026-12-19T05:13:59+00:00 |
| codex-professional | codex | colleague |  |  |  |  |  | unavailable | unreachable | 2026-12-19T05:13:56+00:00 |
| gemini-maintainer | gemini | maintainer |  |  |  |  |  | agy-run-count | not-reported | not probed |

## Counted only (quota not exposed)

| account | provider | model | runs today | runs last 7 days | note |
|---|---|---|---|---|---|
| gemini-maintainer | gemini | gemini-4-neon-high | unavailable | unavailable | subscription quota percentage is unavailable; counts require complete coverage; counts are as of the last complete collection: unavailable |

## Hosts

| host | reachable | claude | codex | note |
|---|---|---|---|---|
| ace-linux-1 | yes | claude-owner | codex-owner |  |
| ace-linux-2 | yes | claude-owner | codex-owner |  |
| gpu-claw | yes | claude-owner | codex-owner |  |
| ace-win-2 | yes | claude-owner | codex-owner |  |
| ace-win-1 | no | claude-professional | codex-professional | exit 3 |
| fleet-collector | yes |  | codex-owner | claude: credentials file has no accessToken |

## Warnings

- ace-linux-1: codex sample's weekly window reset at 2026-12-19T04:52:20+00:00; ignored
- ace-linux-2: codex sample's weekly window reset at 2026-12-19T04:52:21+00:00; ignored
- ace-win-2: codex fingerprint c0c130b8018b differs from codex-owner (78d7e174f2d1)
