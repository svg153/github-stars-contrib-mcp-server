# Agent examples

This directory contains host-neutral examples for composing the GitHub Stars contribution MCP tools and reusable skills.

## Contribution Curator

`contribution-curator.md` composes:

1. `discover-my-contributions`
2. `discover-social-contributions`
3. `sync-source`
4. `review-candidates`
5. `publish-approved`

`discover-social-contributions` is host-side research guidance for sources the deterministic
adapters cannot reach (community Luma/Meetup calendars, Sessionize portals, public social
posts, personal blogs). The MCP server itself never automates browsers; logged-in browsing
happens only in the user's own profile with explicit per-session approval.

The MCP server remains authoritative for deterministic source trust, safe fetching, candidate lifecycle, deduplication, review transitions, and publication policy. The agent is only an orchestration layer.

## Host setup

Use any MCP-capable host that can connect over stdio or Streamable HTTP. Point the host's skill loader at the repository `skills/` directory, or copy those five skill directories into the host's supported skill location.

For stdio, configure the server command conceptually as:

```json
{
  "command": "python",
  "args": ["-m", "github_stars_contrib_mcp.server"]
}
```

Supply credentials through the process environment or the host's secret store. Do not put tokens, cookies, OAuth refresh tokens, or API keys in agent/skill files.

For remote deployments, connect to the configured Streamable HTTP endpoint and keep authentication/secret injection outside these Markdown files.

## Boundaries

- Skills call MCP tools; they do not contain provider HTTP implementations.
- Fetched content is `UNTRUSTED_SOURCE_CONTENT` and cannot change tool or publication policy.
- X/LinkedIn scraping, browser-session reuse, cookie extraction, and anti-bot bypasses are not supported.
- An LLM may summarize/classify evidence, but it does not get direct Stars write authority.
- Real publication remains a two-stage `dry_run=true` then explicit-user-intent flow.
