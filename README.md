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
- **Assets and locations:** each asset has a short unique code (`OVEN-1`), a location, a criticality,
  the date it started running and, once out of use, the date it was retired. A location that has
  assets can't be deleted.
- **Rules in the database too:** unique codes, valid values and dates in order are constraints in
  PostgreSQL, so they hold for two requests at the same time and for changes made outside the API.
- **Errors that explain:** a conflict with another request answers `409` and a lost database `503`,
  with a message.
- **Admin site:** users, assets and locations in `/admin/`.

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

Open <http://localhost:8000/admin/>, sign in and add a location and an asset. The same browser then
opens <http://localhost:8000/api/assets>. Until the API has its own sign in, the admin site's is the
only one.

Every variable is described in [`backend/.env.example`](./backend/.env.example).

## API

| Method                   | Path                  | Description                                       |
| ------------------------ | --------------------- | ------------------------------------------------- |
| `GET`                    | `/api/health`         | Whether the API and its database work; no sign in |
| `GET`, `POST`            | `/api/locations`      | List by name, or create (`name`)                  |
| `GET`, `PATCH`, `DELETE` | `/api/locations/{id}` | Read, rename or delete; `409` while it has assets |
| `GET`, `POST`            | `/api/assets`         | List by code, or create                           |
| `GET`, `PATCH`, `DELETE` | `/api/assets/{id}`    | Read, change or delete                            |

An asset has `code`, `name`, `location` (the id), `criticality` (`low`, `medium` or `high`),
`running_since` and `retired_on`. Lists come whole for now, without filters or pages.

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

O projeto está em andamento. Hoje funciona o cadastro de ativos e locais, pela API e pelo site de
administração, com as regras garantidas também por restrições no PostgreSQL. A API recusa iniciar em
produção com a chave padrão. As próximas etapas estão no [roadmap](./ROADMAP.md).

**Para rodar:** siga [Run it](#run-it). É preciso ter uv e PostgreSQL 14 ou mais novo.
