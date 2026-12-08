# hex-fastapi-core

A reusable, extensible **async** FastAPI + SQLAlchemy 2.0 core library (`pyproject.toml` with `hatchling`, `src/` layout, Python 3.11+).

It provides the foundational building blocks for FastAPI backends so you don't have to rewrite authentication, user management, or async CRUD boilerplate in every project:

- **`common`**:
  - `Base` (`AsyncAttrs` + `DeclarativeBase`), `IDMixin`, `TimestampMixin`
  - `AuthConfig`, `LibraryConfig`
  - `BaseSchema`, `PaginatedResponse[T]`
  - Domain exceptions (`LibraryError`, `NotFoundError`, `AlreadyExistsError`, `ValidationError`, `UnauthorizedError`, `ForbiddenError`) and `register_exception_handlers(app)`
  - Stateless async `BaseCRUDService[Model, CreateSchema, UpdateSchema]` with `get`, `get_optional`, `list`, `create`, `update`, `delete`
- **`core.user`**:
  - Abstract `BaseUser` (`__abstract__ = True`) model
  - `UserService`
  - `UserBase`, `UserCreate`, `UserUpdate`, `UserRead` schemas
  - `build_user_router(...)` factory
- **`core.auth`**:
  - Argon2 password & PIN hashing (`pwdlib`)
  - JWT helpers (`pyjwt`, supporting symmetric HMAC and asymmetric `RS*`/`ES*`)
  - `build_get_current_user(...)` and `build_get_current_superuser(...)` dependencies
  - `build_auth_router(...)` supporting `signup`, `user_id + password` login, `user_id + pin` login, stateless refresh tokens, and logout via `token_version` revocation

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

### 3. Add your own entities and business logic

Once auth and users are running, extend the app with your own domain resources:

1. **Models**: Subclass `IDMixin`, `TimestampMixin`, and `Base` for new SQLAlchemy tables.
2. **Schemas**: Subclass `BaseSchema` (has `from_attributes=True` enabled) for create/update/read Pydantic models.
3. **Services**: Subclass `BaseCRUDService[Model, CreateSchema, UpdateSchema]` to inherit async `get`, `get_optional`, `list`, `create`, `update`, and `delete`. Override `_base_select()` or `_apply_filters()` for custom queries, or add domain methods and raise `ValidationError`, `NotFoundError`, `ForbiddenError`, etc.
4. **Routers**: Create FastAPI `APIRouter`s injecting `get_db`, `get_current_user`, or `build_get_current_superuser(get_current_user)`, and return `PaginatedResponse[YourReadSchema]` for list endpoints.
5. **Migrations (Alembic)**: When moving beyond `create_all`, import `Base` from `hex_fastapi_core` and all your concrete models in `alembic/env.py`, then set `target_metadata = Base.metadata`.

See [`examples/host_app/`](examples/host_app/) in this repository for a complete multi-file reference implementation.

---

## Contributing / Running Library Tests

To run the test suite inside a clone of this repository:

```bash
uv sync --extra dev
uv run pytest
```
