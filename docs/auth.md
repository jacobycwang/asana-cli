# Auth & environment

Check with `asana auth status` (calls `GET /users/me`, never prints the token).

## Environment variables

| Variable | Purpose |
| --- | --- |
| `ASANA_ACCESS_TOKEN` | The credential, sent as `Authorization: Bearer`. The only secret. |
| `ASANA_WORKSPACE` | Default workspace gid. `asana api` expands `{workspace}` in PATH with it; `auth status` shows it. |
| `ASANA_BASE_URL` | API root, default `https://app.asana.com/api/1.0` (tests point it at a mock). |
| `ASANA_USER_AUTH_URL` | Optional link where the user can re-authorize to get REST access; quoted in exit-3 messages. |
| `ASANA_DOCS_DIR` | Directory these docs are read from (default: bundled). |

There is no login command, config file or keyring: this CLI targets headless machines.
The token is never a flag, never printed, never logged, never written to disk.

## Which tokens work

| Token | REST (`asana`) | MCP (`mcpx call asana ...`) |
| --- | --- | --- |
| OAuth access token of an Asana **API app** | yes | no |
| Personal access token (PAT) | yes | no |
| OAuth token of an Asana **MCP app** | no: 401 "This endpoint requires an API app" | yes |

`auth status` reports `token_kind` (`personal_access_token`, `oauth_access_token` or
`unknown`), guessed from the token's format only. An MCP-app token is detected when Asana
rejects it, which ends in exit 3.

OAuth access tokens expire after about an hour; whoever provisions `ASANA_ACCESS_TOKEN` must
refresh it. An expired token gives a plain 401 (exit 1, "Not Authorized" or similar).

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | ok |
| 1 | Asana error (Asana's `errors[].message` on stderr), network error, or `reorder` verification failed |
| 2 | usage error (bad flags, unknown gid in `reorder`, bad JSON) |
| 3 | no REST credential in this environment, or the token is an MCP-app token |

Exit 3 messages say that the `asana` MCP is still usable and, when `ASANA_USER_AUTH_URL` is
set, that re-authorizing at that link adds REST access. Never ask the user to paste a token.
