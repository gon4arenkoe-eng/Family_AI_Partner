# Family AI Partner

Public source snapshot for local development. The second revision includes experimental voice runtime fixes and revised UI contract tests. It has not been verified as a live server deployment.

## Local checks

Use a fresh Python 3.12 virtual environment. Install requirements.txt and requirements-dev.txt with pip. Run python -m pytest and node --check app/ui/app.js. Live tests require separate infrastructure.

## Isolated development only

Copy .env.example to .env locally. Generate unique random hex values for POSTGRES_PASSWORD, GF_SECURITY_ADMIN_PASSWORD, JWT and bootstrap secrets. Replace all placeholder credentials. Review docker compose config --quiet before startup. Local owner mode can bypass login. Keep endpoints on loopback and device integrations disabled until reviewed.

## Recovery limits

This repository excludes private plans, original Git history, operational data, credentials, model files and server-specific services. Use separate encrypted archives and separately stored keys for recovery. Never commit a populated environment file.
