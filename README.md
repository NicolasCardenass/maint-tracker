# Maint Tracker

[![CI](https://github.com/NicolasCardenass/maint-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/NicolasCardenass/maint-tracker/actions/workflows/ci.yml)

> Resumo em português no [final deste arquivo](#resumo-em-português).

**Maintenance work orders for a small team.** The goal is to answer, for each machine: what broke,
who is on it, how long it was stopped and when it needs care again. It is a Django API with
PostgreSQL; a React app comes later.

> Work in progress. This page only describes what already works; the rest is in the
> [roadmap](./ROADMAP.md).

## What works today

- **Health check:** `GET /api/health` runs a query in the database and answers `200`, or `503` when
  it can't.
- **Settings from the environment:** without configuration the API assumes production, and it
  refuses to start there with the default secret key or without the host names of the site.
- **Admin site:** `/admin/`, only with the users for now.

## Run it

Requirements: [uv](https://docs.astral.sh/uv/), which also installs Python 3.12 if needed, and
PostgreSQL 14 or newer. SQLite is not supported: the project relies on PostgreSQL's row locks and
constraints.

Create the database user and the database (`CREATEDB` lets the tests create their own):

```bash
psql -h localhost -U postgres \
  -c "CREATE ROLE maint_tracker LOGIN CREATEDB PASSWORD 'maint_tracker'" \
  -c "CREATE DATABASE maint_tracker OWNER maint_tracker"
```

Then:

```bash
git clone https://github.com/NicolasCardenass/maint-tracker.git
cd maint-tracker/backend
cp .env.example .env   # adjust MAINT_DB_* if your PostgreSQL is not on localhost:5432
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Open <http://localhost:8000/api/health> and <http://localhost:8000/admin/>.

Every variable is described in [`backend/.env.example`](./backend/.env.example).

## Checks

In `backend/`, with PostgreSQL running:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

CI runs the same commands, and checks that the migrations match the models and that Django finds
nothing wrong with the production settings.

## License

[MIT](./LICENSE) © Nicolas Cardenas

---

## Resumo em português

**Maint Tracker** é um sistema de ordens de manutenção para equipes pequenas: o que quebrou, quem
está cuidando, quanto tempo a máquina ficou parada e quando ela precisa de cuidado de novo. É uma API
em Django com PostgreSQL; o aplicativo em React vem depois.

O projeto está em andamento. Hoje funcionam a verificação de saúde, que consulta o banco, as
configurações por variáveis de ambiente, com recusa de iniciar em produção com a chave padrão, e o
site de administração com os usuários. As próximas etapas estão no [roadmap](./ROADMAP.md).

**Para rodar:** siga [Run it](#run-it). É preciso ter uv e PostgreSQL 14 ou mais novo.
