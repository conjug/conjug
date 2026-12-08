# Conjug

Web application for looking up and practicing Spanish and Italian verb
conjugation. Version 2, codenamed **Ch'aku**, is being rebuilt on the
`conjug-chaku` branch.

English | [Français](README.fr.md)

## Project status

The deployed Ccara version remains in the repository as a compatibility
reference while Ch'aku is built alongside it. The v2 architecture replaces the
legacy implementation without breaking access to existing accounts and XP.

## Repository

| Path | Content |
| --- | --- |
| `frontend/` | React, TypeScript, Vite and Tailwind client, served by nginx |
| `backend/` | Flask and SQLAlchemy API on MariaDB, served by gunicorn |
| `admin/` | Administration panel (private submodule) |

## Development

```bash
cp .env.exemple .env
docker compose up --build
```

The client is served on <http://localhost:5173> and the API on
<http://localhost:5000>.

## Production

```bash
cp .env.prod.exemple .env.prod
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
```

The empty variables in `.env.prod` are required. No port is published: route
the public domain to `user-frontend` on port 80.

## Contributing and security

- [Contribution guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Ch'aku product brief](docs/product-brief.md)
- [Ch'aku architecture](docs/architecture/overview.md)
- [Legacy compatibility baseline](docs/legacy-compatibility.md)

Report vulnerabilities through GitHub private vulnerability reporting, not a
public issue.

## License

Source code is licensed under the [MIT License](LICENSE.md). Original v2
content and linguistic data are licensed under
[CC BY 4.0](CONTENT_LICENSE.md) unless documented otherwise.
