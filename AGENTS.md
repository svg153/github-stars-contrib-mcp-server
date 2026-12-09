# Agents integration guide

Source of truth: `src/github_stars_contrib_mcp/tools/*` and `src/github_stars_contrib_mcp/utils/*`.

## Protocol/API contract

- MCP server: official Python MCP SDK 2.x (`MCPServer`), protocol revision `2026-07-28`.
- Contributions: REST `https://stars.github.com/api/contributions`.
- Profile/link/public Stars operations: keep GraphQL only where the reviewed migration provides no documented REST replacement.

## Contribution tools

- `list_contributions(page=1, all_pages=false)` — authenticated REST GET with pagination (10 per page); `all_pages=true` walks every page for a full duplicate-check baseline.
- `create_contribution(data)` — REST POST one item.
- `create_contributions(data)` — mixed batch: items carrying `client_id` are written via the idempotent REST PUT upsert; items without one go through a single REST POST batch.
- `upsert_contribution(client_id, data)` — REST PUT by stable caller-controlled client ID; pass the complete contribution.

The Stars batch POST ignores any caller-provided client ID and stores `externalId: null`, so batch-only records can never be updated idempotently afterwards. Pass a stable `client_id` per item whenever a batch may be re-run. Client IDs are 1-255 characters using letters, numbers, `.`, `_`, `:`, or `-`, and are immutable once bound.

Never translate a legacy GraphQL contribution/server ID into a REST `client_id`. Do not invent a contribution DELETE operation; deletion is a Stars web UI operation.

Example agent call:

```text
upsert_contribution(client_id="post:example", data={title, url, type, date, description})
-> {"success": true, "data": {...}, "error": null}
```

## Prompts

Five prompts validate arguments and return the tool call to perform: `contribution_create`, `contribution_update`, `contributions_summary`, `contributions_search`, `contributions_stats`.

- Prefer a prompt over hand-building a payload: it maps the draft onto the correct REST operation and reports missing fields.
- A rejected argument returns text starting with `[ERROR] <prompt name>` followed by JSON (`prompt`, `field_errors`, optional `suggestions`, optional `hint`). Branch on `field_errors`; do not parse the prose.
- `contribution_update` is a read-modify-write. Read the current contributions with `list_contributions`, take each item's `id` as the REST `clientId`, merge the requested changes and send the complete payload.
- The SDK 2.x `completion/complete` handler completes `type` (all `ContributionType` values) and `group_by` (`month`, `type`, `year`) by prefix.
- Only `contribution_update.client_id` is declared required. The SDK rejects a missing required argument with `-32602` before the handler runs, so that prompt's own `client_id` error text is reachable in-process only; every other argument is optional by design, and the prompt reports what is missing instead of failing.

## Links and platform normalization

Valid platforms: `TWITTER`, `MEDIUM`, `LINKEDIN`, `README`, `STACK_OVERFLOW`, `DEV_TO`, `MASTODON`, `OTHER`. Normalize compatibility aliases before calling GraphQL: `GITHUB -> README`, `WEBSITE -> OTHER`.

## Transport

- Prefer `stdio` locally and `streamable-http` for deployed servers.
- `http` is a compatibility alias for `streamable-http`.
- SSE is legacy-only.
- Transport options belong on `MCPServer.run()`.

## Configuration

- `STARS_API_TOKEN`
- `STARS_API_URL` and `STARS_CONTRIBUTIONS_API_URL`
- `STARS_AUTH_MODE=both|bearer|cookie`
- `STARS_USER_AGENT`
- `LOG_LEVEL`
- `MCP_TRANSPORT`, `MCP_HOST`, `MCP_PORT`, `MCP_PATH`

## Reliability rules

- Retry only transient Stars responses (`429` and `5xx`); do not retry permanent `4xx` failures.
- Never log credentials. DEBUG GraphQL variable logging must redact token/secret/password/auth/cookie keys.
- Keep contribution behavior aligned with `ahmadawais/github-stars-contributions` rather than retired GraphQL mutations.
- New contribution writes are REST-only.
- Do not reintroduce `FastMCP`; use the official MCP Python SDK 2.x.
- Unit CI must not depend on `STARS_API_TOKEN`; integration tests belong in the dedicated integration workflow.
