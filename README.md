# hex-fastapi-core

A reusable, extensible **async** FastAPI + SQLAlchemy 2.0 core library (`pyproject.toml` with `hatchling`, `src/` layout, Python 3.11+).

It provides the foundational building blocks for FastAPI backends using a **LEGO Modular Architecture** (a tiny, domain-agnostic `core` plus self-contained `features` bricks) so you don't have to rewrite authentication, user management, or async CRUD boilerplate in every project:

- **`core`** (domain-agnostic foundation):
  - `Base` (`AsyncAttrs` + `DeclarativeBase`), `IDMixin`, `TimestampMixin`
  - `LibraryConfig`, `get_db` placeholder
  - `BaseSchema`, `PaginatedResponse[T]`
  - Domain exceptions (`LibraryError`, `NotFoundError`, `AlreadyExistsError`, `ValidationError`, `UnauthorizedError`, `ForbiddenError`) and `register_exception_handlers(app)`
  - Stateless async `BaseCRUDService[Model, CreateSchema, UpdateSchema]` with `get`, `get_optional`, `list`, `create`, `update`, `delete`
- **`features.user`** (portable user brick):
  - Abstract `BaseUser` (`__abstract__ = True`) model
  - `UserService`
  - `UserBase`, `UserCreate`, `UserUpdate`, `UserRead` schemas
  - `build_user_router(...)` factory
- **`features.auth`** (portable auth brick):
  - `AuthConfig`
  - Argon2 password & PIN hashing (`pwdlib`)
  - JWT helpers (`pyjwt`, supporting symmetric HMAC and asymmetric `RS*`/`ES*`)
  - `build_get_current_user(...)` and `build_get_current_superuser(...)` dependencies
  - `build_auth_router(...)` supporting `signup`, `user_id + password` login, `user_id + pin` login, stateless refresh tokens, and logout via `token_version` revocation

---

## Project Structure

```text
src/hex_fastapi_core/
├── __init__.py                   # Top-level public barrel
├── core/                         # Tiny, domain-agnostic foundation
│   ├── config.py                 # LibraryConfig (pagination defaults)
│   ├── crud.py                   # BaseCRUDService
│   ├── database.py               # Base, IDMixin, TimestampMixin
│   ├── dependencies.py           # get_db placeholder
│   ├── exceptions.py             # LibraryError hierarchy & handlers
│   └── schemas.py                # BaseSchema & PaginatedResponse[T]
└── features/                     # Self-contained portable feature bricks
    ├── auth/                     # __init__.py barrel + config, dependencies, router, schemas, security
    └── user/                     # __init__.py barrel + models, router, schemas, service
examples/host_app/
├── main.py                       # App bootstrap & router wiring
└── features/
    ├── users/                    # Concrete AppUser & extended user schemas
    └── items/                    # Complete CRUD LEGO brick blueprint
tests/
├── core/                         # Core config, CRUD & exception handler tests
└── features/                     # Auth, User & host entity extension tests
```

---

## Installing in a Fresh Empty Folder (with `uv`)

### Prerequisites

- **Python 3.11+**
- **[`uv`](https://docs.astral.sh/uv/)** installed

### 1. Create and initialize a new project

```bash
mkdir my-app
cd my-app
uv init --no-package
```

### 2. Install `hex-fastapi-core` and runtime dependencies

You will also need an ASGI server (`uvicorn`) and an async SQLAlchemy driver (`aiosqlite` for SQLite or `asyncpg` for PostgreSQL):

```bash
uv add "hex-fastapi-core @ git+https://github.com/hexakomp/hex-python-template.git" uvicorn aiosqlite
```

*(If you are developing against a local clone of this repository instead of GitHub, use `uv add --editable /path/to/hex-python-template uvicorn aiosqlite`.)*

---

## What to Do Next

### 1. Create your FastAPI app (`main.py`)

`uv init --no-package` creates a `main.py` at the project root. Replace its contents with a minimal app that defines your concrete `User` model, wires `AuthConfig` and `UserService`, and mounts the auth and user routers:

```python
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import Field
from sqlalchemy import String
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column

from hex_fastapi_core import (
    AuthConfig,
    Base,
    BaseUser,
    UserCreate,
    UserRead,
    UserService,
    UserUpdate,
    build_auth_router,
    build_get_current_user,
    build_user_router,
    register_exception_handlers,
)


# 1. Define your concrete User model
class AppUser(BaseUser):
    __tablename__ = "users"

    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)


# 2. Extend the user schemas (optional, if you added custom columns)
class AppUserCreate(UserCreate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserUpdate(UserUpdate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserRead(UserRead):
    full_name: str | None = None


# 3. Configure async SQLAlchemy
engine = create_async_engine("sqlite+aiosqlite:///./app.db")
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


# 4. Initialize FastAPI and wire hex-fastapi-core
app = FastAPI(title="My App", lifespan=lifespan)
register_exception_handlers(app)


@app.get("/", tags=["health"])
async def root() -> dict[str, str]:
    return {"message": "Hexbase is running"}

auth_config = AuthConfig(secret_key="change-me-to-a-long-random-secret-key")
user_service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)

get_current_user = build_get_current_user(
    auth_config=auth_config,
    get_db=get_db,
    user_service=user_service,
)

app.include_router(
    build_auth_router(
        auth_config=auth_config,
        get_db=get_db,
        user_service=user_service,
        create_schema=AppUserCreate,
        read_schema=AppUserRead,
    )
)
app.include_router(
    build_user_router(
        service=user_service,
        get_db=get_db,
        get_current_user=get_current_user,
        create_schema=AppUserCreate,
        update_schema=AppUserUpdate,
        read_schema=AppUserRead,
    )
)
```

### 2. Run the server and test the API

```bash
uv run uvicorn main:app --reload
```

Open **`http://127.0.0.1:8000/docs`** in your browser to try the built-in endpoints in Swagger UI:

- `POST /auth/signup` — register a user (supports `password` and optional `pin`)
- `POST /auth/login` — log in with `user_id` + `password`
- `POST /auth/login/pin` — log in with `user_id` + `pin`
- `GET /users/me` — fetch the authenticated user (pass `Authorization: Bearer <access_token>`)
- `POST /auth/refresh` / `POST /auth/logout` — refresh or revoke tokens

### 3. Add your own entities and business logic (LEGO Feature Bricks)

Once auth and users are running, add each domain resource as a self-contained **LEGO feature brick** under `features/<entity>/` (following the **No Single-File Folders** rule—keep 1-file categories flat inside `features/<entity>/` and expose public symbols from `__init__.py`):

1. **Models (`models.py`)**: Subclass `IDMixin`, `TimestampMixin`, and `Base` for new SQLAlchemy tables.
2. **Schemas (`schemas.py`)**: Subclass `BaseSchema` (has `from_attributes=True` enabled) for create/update/read Pydantic models.
3. **Services (`service.py`)**: Subclass `BaseCRUDService[Model, CreateSchema, UpdateSchema]` to inherit async `get`, `get_optional`, `list`, `create`, `update`, and `delete`. Override `_base_select()` or `_apply_filters()` for custom queries, or add domain methods and raise `ValidationError`, `NotFoundError`, `ForbiddenError`, etc.
4. **Routers (`router.py`)**: Create FastAPI `APIRouter`s injecting `get_db`, `get_current_user`, or `build_get_current_superuser(get_current_user)`, and return `PaginatedResponse[YourReadSchema]` for list endpoints.
5. **Public Barrel (`__init__.py`)**: Re-export the feature's models, schemas, service, and router factory.
6. **Migrations (Alembic)**: When moving beyond `create_all`, import `Base` from `hex_fastapi_core` and all your concrete models in `alembic/env.py`, then set `target_metadata = Base.metadata`.

See [`examples/host_app/`](examples/host_app/) (specifically [`examples/host_app/features/items/`](examples/host_app/features/items/)) in this repository for a complete LEGO-structured reference implementation.

---

## Coding Agent Bootstrap Prompt

Copy and paste the prompt below into your coding agent (Antigravity, Cursor, Claude Code, etc.) right after setting up a new FastAPI project with `hex-fastapi-core`. Fill in the bracketed placeholders first:

```markdown
I am building a new async FastAPI backend using `hex-fastapi-core` (`https://github.com/hexakomp/hex-python-template.git`).
Help me bootstrap the project using the LEGO Modular Architecture:

- **Project / Package Name (snake_case)**: `[e.g. acme_api]`
- **App Title**: `[e.g. Acme Inventory API]`
- **Database URL**: `[e.g. sqlite+aiosqlite:///./acme.db or postgresql+asyncpg://...]`
- **Custom User Columns**: `[e.g. full_name, role]`
- **Primary Domain Features / Bricks to Build**: `[e.g. products, orders]`

Please perform the following actions:
1. Structure the app with a tiny, domain-agnostic `core/` (DB session/engine, settings) and self-contained feature bricks under `features/<feature>/` (`__init__.py` barrel + `models.py`, `schemas.py`, `service.py`, `router.py`, keeping 1-file categories flat without single-file subfolders).
2. Define `features/users/` subclassing `BaseUser` and `UserCreate`/`UserUpdate`/`UserRead` for any custom user columns.
3. Build each domain feature brick by subclassing `IDMixin`, `TimestampMixin`, `Base`, `BaseSchema`, and `BaseCRUDService`, and exposing `APIRouter` factories returning `PaginatedResponse[...]`.
4. Wire `FastAPI()`, `register_exception_handlers(app)`, `AuthConfig`, `UserService`, `build_auth_router(...)`, `build_user_router(...)`, and feature routers in `main.py` (no global `FastAPI()` inside feature bricks).
5. Run `uv run pytest`, `uv run ruff check .`, and `uv run mypy src` (or your project's test/lint suite) and report the results.
```

---

## Contributing / Running Library Tests

To run the test suite inside a clone of this repository:

```bash
uv sync --extra dev
uv run pytest
```
