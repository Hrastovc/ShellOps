# Deployment

ShellOps production layout:

- **API:** systemd unit (`deploy/templates/shellops-api.service.in`)
- **UI:** static files from `frontend/`
- **Config:** `/etc/shellops/env` and `/etc/shellops/users.d/*.yaml`

## Environment file

```bash
sudo mkdir -p /etc/shellops/users.d
sudo cp deploy/templates/env.example /etc/shellops/env
# edit SHELLOPS_ROOT and paths
```

## systemd

Render placeholders and install:

```bash
sed -e 's|@SHELLOPS_SERVICE_USER@|shellops|g' \
    -e 's|@SHELLOPS_SERVICE_GROUP@|shellops|g' \
    -e 's|@SHELLOPS_ROOT@|/opt/shellops|g' \
    -e 's|@SHELLOPS_API_HOST@|127.0.0.1|g' \
    -e 's|@SHELLOPS_API_PORT@|8000|g' \
    deploy/templates/shellops-api.service.in | sudo tee /etc/systemd/system/shellops-api.service

sudo systemctl daemon-reload
sudo systemctl enable --now shellops-api
```

## Apache

```bash
sed -e 's|@SHELLOPS_ROOT@|/opt/shellops|g' \
    -e 's|@SHELLOPS_SERVER_NAME@|shellops.local|g' \
    deploy/templates/apache/shellops.conf.in | sudo tee /etc/apache2/sites-available/shellops.conf

sudo a2enmod proxy proxy_http headers
sudo a2ensite shellops.conf
sudo systemctl reload apache2
```

Ensure Apache can traverse parent directories to `DocumentRoot` (`chmod o+x` on home segments if needed).

## nginx

```nginx
server {
    listen 80;
    server_name shellops.local;
    root /opt/shellops/frontend;

    location /api/ {
        proxy_pass http://127.0.0.1:8000/api/;
        proxy_set_header Host $host;
    }
}
```

## Caddy

```caddy
shellops.local {
    root * /opt/shellops/frontend
    reverse_proxy /api/* 127.0.0.1:8000
    file_server
}
```

## Docker Compose (optional)

See [deploy/compose/docker-compose.yml](../deploy/compose/docker-compose.yml) for a portable API + Caddy profile.

## User layers on production hosts

```bash
sudo cp deploy/templates/users.d/example.yaml /etc/shellops/users.d/you.yaml
shellops sync --user you
```

Pin `ref` to full git SHAs in production — see [security.md](security.md).
