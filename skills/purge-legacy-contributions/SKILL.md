---
name: purge-legacy-contributions
description: Delete legacy GitHub Stars contributions (externalId=null) that the REST API cannot remove, via browser console replay or local script with session cookies.
---

# Purge legacy contributions

Legacy contributions created before the REST Contributions API migration have
`externalId: null` and **cannot be deleted through the REST API** (`DELETE` returns
`405`). They can only be removed through the stars.github.com web UI, whose delete
is a Next.js server action:

```
POST https://stars.github.com/me/contributions
content-type: text/plain;charset=UTF-8
next-action: <action-hash>
body: ["<serverId>"]
```

Authentication is via the browser's NextAuth session cookies; the REST bearer token
does **not** work on this route.

## Identify the targets first

List all pages with `GET https://stars.github.com/api/contributions?page=N` using the
bearer token. Any item **without** `externalId` is a legacy orphan and is a deletion
target. Collect its server `id` (never confuse it with `client_id`/`externalId`).

## Option A — Browser console (recommended, no cookie export)

Uses the logged-in browser session directly; nothing sensitive leaves the browser.

1. Edit `TARGETS` in `browser_delete.js` with the `[serverId, label]` pairs.
2. Open `https://stars.github.com/me/contributions` (logged in) → DevTools console (F12) → paste the script.
3. Delete **one** legacy entry manually from the page. The script intercepts the request and captures the current `next-action` hash, deployment id and headers.
4. Run `starsDeleteReplay()`: it re-sends the captured request for every remaining target with the id substituted.
5. Watch for the final `FIN:` line. A `401/403` stops the loop (session expired).

Success signal per request: RSC flight response (>1 KB). Any tiny/empty body means
the replay silently did nothing.

## Option B — Local script with session cookies

1. Copy the two NextAuth cookies (`__Host-next-auth.csrf-token`,
   `__Secure-next-auth.session-token`) from browser devtools → Application → Cookies
   → `https://stars.github.com`.
2. Edit `delete_with_cookie.ps1`: fill the `Cookie` string, `NextAction` hash,
   `DeploymentId` and the `Ids` list. Re-capture those two hashes from a fresh manual
   deletion (they change with every stars.github.com deploy).
3. Run `pwsh ./delete_with_cookie.ps1` (works on PowerShell 5.1 too).

**Critical quirk:** the script must use `curl.exe`. `Invoke-WebRequest` returns a
silent `200 {}` no-op for this server action even with correct headers. Treat any
response body smaller than ~1 KB as a failure and stop.

## Verify afterwards

Page through `GET /api/contributions?page=N` with the bearer token and confirm
`pagination.total` dropped accordingly and no item has `externalId: null`.
Pagination is nested under `pagination` (`page`, `limit`, `total`, `totalPages`),
not at the response root.

## Safety

- Never commit cookies, session tokens, or `.env.local` content.
- Never translate a legacy server `id` into a REST `client_id`.
- Deletion is irreversible; confirm the target list with the user before running.
- Space requests out (~600 ms) to avoid rate limiting.
