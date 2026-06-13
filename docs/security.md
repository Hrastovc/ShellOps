# Security

ShellOps defaults to **LAN-friendly open API** behavior. Harden before exposing beyond trusted networks.

## API key

Set in `/etc/shellops/env`:

```bash
SHELLOPS_API_KEY=long-random-secret
```

Clients must send `X-ShellOps-Key: long-random-secret` (or `Authorization: Bearer …`) on all endpoints except `/api/health`.

## CORS

Restrict origins in config:

```bash
SHELLOPS_CORS_ORIGINS=https://shellops.example.com
```

Multiple origins: comma-separated. Default `*` is suitable for development only.

## Bind to localhost

Keep the API on `127.0.0.1` and terminate TLS at Apache/nginx/Caddy. Never expose uvicorn directly on `0.0.0.0` without authentication.

## Apache basic auth (example)

```apache
<Location /api>
    AuthType Basic
    AuthName "ShellOps"
    AuthUserFile /etc/apache2/.htpasswd-shellops
    Require valid-user
</Location>
```

Combine with API key for defense in depth.

## Layer repo allowlist

```yaml
allowed_repo_hosts:
  - github.com
  - git.internal.example
```

Sync rejects remotes whose hostname is not listed.

## Pin refs to SHAs

```yaml
ref: a1b2c3d4e5f6789012345678901234567890abcd
```

Floating branches (`main`) are convenient in development but mutable in production.

## Job execution user

Each user yaml sets `unix_user`. Workers from that user's layers should run as that account. The API service needs permission to invoke `runuser -u unix_user` (or run the API itself as a shared orchestrator account with sudo rules — document your site policy).

**Recommendation:** dedicated `shellops` service account + passwordless `runuser` for approved unix users.

## Secrets

- Never commit `.env`, deploy keys, or `/etc/shellops/env`
- Keep SSH keys mode `600`, owned by root or the sync service account

## Threat model (non-goals)

ShellOps does not sandbox bash workers. Manifest authors with layer write access can execute code as `unix_user`. Treat layer repos like production code sources.
