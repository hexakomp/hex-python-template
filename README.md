# hex-fastapi-core

A reusable, extensible **async** FastAPI + SQLAlchemy 2.0 core library packaged with `pyproject.toml` (`hatchling`) using a `src/` layout.

It provides:
- **`common`**: `Base` (`AsyncAttrs` + `DeclarativeBase`), `IDMixin`, `TimestampMixin`, `AuthConfig`, `BaseSchema`, `PaginatedResponse[T]`, domain exceptions + `register_exception_handlers(app)`, and a stateless async `BaseCRUDService`.
- **`core.user`**: Abstract `BaseUser` (`__abstract__ = True`), `UserService`, `UserCreate` / `UserUpdate` / `UserRead`, and `build_user_router(...)`.
- **`core.auth`**: Argon2 password & PIN hashing (`pwdlib`), JWT helpers (`pyjwt`, supporting both symmetric HMAC and asymmetric `RS*`/`ES*` with `public_key`), `build_get_current_user(...)`, and `build_auth_router(...)` supporting both `user_id + password` and `user_id + pin` login. Refresh tokens are stateless and reusable until expiration or revocation via `token_version` (on logout, password/PIN change, or active/superuser status change).

---

## Installation & Importing in a Host App

### 1. Install the package

Requires **Python 3.11+**. You will also need an ASGI server (such as `uvicorn`) and an async SQLAlchemy driver for your database (e.g., `aiosqlite` for SQLite or `asyncpg` for PostgreSQL).

Install directly from GitHub with `uv` or `pip`:

```bash
# Using uv
uv add "hex-fastapi-core @ git+https://github.com/hexakomp/hex-python-template.git"

# Using pip
pip install "hex-fastapi-core @ git+https://github.com/hexakomp/hex-python-template.git"
```

Or add it to your host app's `pyproject.toml`:

```toml
dependencies = [
    "hex-fastapi-core @ git+https://github.com/hexakomp/hex-python-template.git",
    "uvicorn[standard]>=0.30.0",
    "aiosqlite>=0.20.0", # or asyncpg for PostgreSQL
]
```

For local development against a cloned copy of this repository, install in editable mode:

```bash
pip install -e /path/to/hex-python-template
```

> `examples/` and `tests/` are excluded from the built wheel—only `src/hex_fastapi_core/` is installed into your host app.

### 2. Import from `hex_fastapi_core`

All public models, schemas, services, router factories, auth helpers, and exceptions are re-exported at the top-level `hex_fastapi_core` package (and are also available from `hex_fastapi_core.common`, `hex_fastapi_core.core.auth`, and `hex_fastapi_core.core.user`):

```python
from hex_fastapi_core import (
    AuthConfig,
    Base,
    BaseCRUDService,
    BaseSchema,
    BaseUser,
    IDMixin,
    PaginatedResponse,
    TimestampMixin,
    UserCreate,
    UserRead,
    UserService,
    UserUpdate,
    build_auth_router,
    build_get_current_superuser,
    build_get_current_user,
    build_user_router,
    register_exception_handlers,
)
```

---

## Running the Example App (`examples/host_app`)

The repository includes a ready-to-run host application in [`examples/host_app/`](examples/host_app/) backed by SQLite (`./example_app.db`, created automatically on startup via `lifespan`).

> **Important:** Run the commands below from the **repository root** (`hex-python-template/`), **not** from inside `examples/host_app/`, because `examples/host_app/main.py` imports `examples.host_app.*`.
>
> If you are currently in `examples/host_app/`, return to the root first:
> ```bash
> cd ../..
> ```

### Start the Example Server

**Using `uv` (recommended — uses the project `.venv` automatically):**

```bash
uv sync --extra dev
uv run --with uvicorn uvicorn examples.host_app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Using `pip` in a virtual environment:**

```bash
pip install -e ".[dev]" uvicorn
python -m uvicorn examples.host_app.main:app --host 0.0.0.0 --port 8000 --reload
```

The server will start at `http://127.0.0.1:8000` with interactive Swagger UI at `http://127.0.0.1:8000/docs`.

### Try the Example Endpoints

You can test the full auth + CRUD flow in Swagger UI or via `curl`:

1. **Register a user** (`POST /users`):
   ```bash
   curl -X POST http://127.0.0.1:8000/users \
     -H "Content-Type: application/json" \
     -d '{"user_id": "alice", "password": "StrongPassword123!", "pin": "1234", "full_name": "Alice"}'
   ```
2. **Log in with password** (`POST /auth/login`) or **PIN** (`POST /auth/login/pin`):
   ```bash
   curl -X POST http://127.0.0.1:8000/auth/login \
     -H "Content-Type: application/json" \
     -d '{"user_id": "alice", "password": "StrongPassword123!"}'
   ```
   Copy `access_token` (and `refresh_token`) from the JSON response.
3. **Call authenticated endpoints** (`GET /users/me`, `POST /items`, `GET /items`, `GET /items/health/ping`):
   ```bash
   curl http://127.0.0.1:8000/users/me \
     -H "Authorization: Bearer <access_token>"
   ```
4. **Refresh or revoke tokens** (`POST /auth/refresh`, `POST /auth/logout`):
   ```bash
   curl -X POST http://127.0.0.1:8000/auth/logout \
     -H "Content-Type: application/json" \
     -d '{"refresh_token": "<refresh_token>"}'
   ```

---

## Implementing a New Entity in Your Host App

After installing `hex-fastapi-core`, follow this 5-step pattern (see [`examples/host_app/`](examples/host_app/) for a complete working reference) to wire auth/users and add your own entities:

### 1. Define Your Models (`models.py`)

Subclass `BaseUser` for your concrete `users` table, and compose `IDMixin`, `TimestampMixin`, and `Base` for new entities:

```python
from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from hex_fastapi_core import Base, BaseUser, IDMixin, TimestampMixin


class AppUser(BaseUser):
    __tablename__ = "users"

    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)


class Project(IDMixin, TimestampMixin, Base):
    __tablename__ = "projects"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
```

> If you are building an **abstract** base model (`__abstract__ = True`), wrap foreign keys with `@declared_attr` (see `AbstractItem` in [`examples/host_app/models.py`](examples/host_app/models.py)).

### 2. Define Your Schemas (`schemas.py`)

Subclass `BaseSchema` (which already enables `from_attributes=True`) for entity payloads, and subclass `UserCreate` / `UserUpdate` / `UserRead` if you added custom user columns:

```python
from datetime import datetime
from pydantic import Field
from hex_fastapi_core import BaseSchema, UserCreate, UserRead, UserUpdate


class AppUserCreate(UserCreate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserUpdate(UserUpdate):
    full_name: str | None = Field(default=None, max_length=150)


class AppUserRead(UserRead):
    full_name: str | None = None


class ProjectCreate(BaseSchema):
    name: str = Field(..., min_length=1, max_length=120)


class ProjectUpdate(BaseSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    is_archived: bool | None = None


class ProjectRead(BaseSchema):
    id: int
    name: str
    is_archived: bool
    owner_id: int
    created_at: datetime
    updated_at: datetime
```

### 3. Create a Service (`service.py`)

Subclass `BaseCRUDService[Model, CreateSchema, UpdateSchema]`. You immediately inherit async `get`, `get_optional`, `list`, `create`, `update`, and `delete`:

```python
from hex_fastapi_core import BaseCRUDService
from my_app.models import Project
from my_app.schemas import ProjectCreate, ProjectUpdate


class ProjectService(BaseCRUDService[Project, ProjectCreate, ProjectUpdate]):
    pass
```

### 4. Build a Router (`router.py`)

Inject `get_db` and `get_current_user` into FastAPI routes and return `PaginatedResponse[ProjectRead]` for list endpoints:

```python
from collections.abc import AsyncGenerator, Callable
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core import ForbiddenError, PaginatedResponse
from my_app.schemas import ProjectCreate, ProjectRead, ProjectUpdate
from my_app.service import ProjectService


def build_project_router(
    *,
    service: ProjectService,
    get_db: Callable[[], AsyncGenerator[AsyncSession, None]],
    get_current_user: Callable[..., Any],
) -> APIRouter:
    router = APIRouter(prefix="/projects", tags=["projects"])

    @router.get("", response_model=PaginatedResponse[ProjectRead])
    async def list_projects(
        skip: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=200),
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> PaginatedResponse[ProjectRead]:
        items, total = await service.list(db, skip=skip, limit=limit, owner_id=current_user.id)
        return PaginatedResponse[ProjectRead](
            items=[ProjectRead.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    @router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
    async def create_project(
        payload: ProjectCreate,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> ProjectRead:
        project = await service.create(db, payload, owner_id=current_user.id)
        return ProjectRead.model_validate(project)

    @router.get("/{project_id}", response_model=ProjectRead)
    async def get_project(
        project_id: int,
        db: AsyncSession = Depends(get_db),
        current_user: Any = Depends(get_current_user),
    ) -> ProjectRead:
        project = await service.get(db, project_id)
        if not current_user.is_superuser and project.owner_id != current_user.id:
            raise ForbiddenError("Not enough permissions")
        return ProjectRead.model_validate(project)

    return router
```

### 5. Wire Everything in `main.py`

```python
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from hex_fastapi_core import (
    AuthConfig,
    Base,
    UserService,
    build_auth_router,
    build_get_current_user,
    build_user_router,
    register_exception_handlers,
)
from my_app.models import AppUser, Project
from my_app.router import build_project_router
from my_app.schemas import AppUserCreate, AppUserRead, AppUserUpdate
from my_app.service import ProjectService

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


app = FastAPI(title="My App", lifespan=lifespan)
register_exception_handlers(app)  # Maps LibraryError subclasses to HTTP status codes

auth_config = AuthConfig(secret_key="change-me-in-production")
user_service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
project_service = ProjectService(Project)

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
app.include_router(
    build_project_router(
        service=project_service,
        get_db=get_db,
        get_current_user=get_current_user,
    )
)
```

Run your host app with Uvicorn:

```bash
uv run uvicorn my_app.main:app --reload
```

---

## Extending Beyond CRUD

`BaseCRUDService` and the router factories are designed to be subclassed and composed for non-CRUD workflows:

### 1. Override `BaseCRUDService` Query & Persistence Hooks

Without rewriting pagination, commit/flush handling, or `IntegrityError` mapping, you can override:

- `_base_select()` — add default filters (e.g., exclude soft-deleted rows) or `selectinload(...)` joins.
- `_apply_filters(stmt, **filters)` — support custom search/range filters instead of plain equality.
- `_prepare_create_data(obj_in, **extra_fields)` / `_prepare_update_data(obj_in, **extra_fields)` — transform payloads before model instantiation/update.
- `create(...)` / `update(...)` / `delete(...)` — add domain validation or side effects.

```python
from typing import Any
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core import BaseCRUDService, ValidationError
from my_app.models import Project
from my_app.schemas import ProjectCreate, ProjectUpdate


class ProjectService(BaseCRUDService[Project, ProjectCreate, ProjectUpdate]):
    def _base_select(self) -> Select[tuple[Project]]:
        # Hide archived projects by default in get/list
        return select(self.model).where(self.model.is_archived.is_(False))

    def _apply_filters(self, stmt: Select[tuple[Project]], **filters: Any) -> Select[tuple[Project]]:
        search = filters.pop("search", None)
        stmt = super()._apply_filters(stmt, **filters)
        if search:
            stmt = stmt.where(self.model.name.ilike(f"%{search}%"))
        return stmt

    async def create(
        self,
        db: AsyncSession,
        obj_in: ProjectCreate,
        *,
        commit: bool = True,
        **extra_fields: Any,
    ) -> Project:
        if obj_in.name.strip().lower() == "admin":
            raise ValidationError("Reserved project name")
        return await super().create(db, obj_in, commit=commit, **extra_fields)
```

### 2. Add Custom Business Methods & Domain Exceptions

Add domain actions (state transitions, aggregations, bulk operations) directly on your service and raise `hex_fastapi_core` exceptions (`ValidationError` -> 422, `NotFoundError` -> 404, `AlreadyExistsError` -> 409, `ForbiddenError` -> 403, `UnauthorizedError` -> 401), which `register_exception_handlers(app)` converts to JSON responses automatically:

```python
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core import ValidationError


class ProjectService(BaseCRUDService[Project, ProjectCreate, ProjectUpdate]):
    async def archive(self, db: AsyncSession, project_id: int) -> Project:
        project = await self.get(db, project_id)
        if project.is_archived:
            raise ValidationError("Project is already archived")
        project.is_archived = True
        await db.commit()
        await db.refresh(project)
        return project

    async def count_by_owner(self, db: AsyncSession, owner_id: int) -> int:
        stmt = select(func.count()).select_from(Project).where(Project.owner_id == owner_id)
        return int((await db.execute(stmt)).scalar_one())
```

### 3. Add Custom Non-CRUD Endpoints & Admin-Only Routes

Attach custom routes inside your router factory or directly onto any returned `APIRouter` (including the routers returned by `build_user_router` or `build_auth_router`), and use `build_get_current_superuser` for admin-only endpoints:

```python
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from hex_fastapi_core import build_get_current_superuser

get_current_superuser = build_get_current_superuser(get_current_user)

@project_router.post("/{project_id}/archive", response_model=ProjectRead)
async def archive_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: AppUser = Depends(get_current_superuser),
) -> ProjectRead:
    project = await project_service.archive(db, project_id)
    return ProjectRead.model_validate(project)
```

### 4. Atomic Multi-Step Transactions (`commit=False`)

Pass `commit=False` to `create()`, `update()`, or `delete()` to `flush()` changes within the current transaction without committing, then call `await db.commit()` once all steps succeed:

```python
async def create_user_with_default_project(
    db: AsyncSession,
    user_in: AppUserCreate,
) -> tuple[AppUser, Project]:
    user = await user_service.create(db, user_in, commit=False)
    project = await project_service.create(
        db,
        ProjectCreate(name="Default Project"),
        commit=False,
        owner_id=user.id,
    )
    await db.commit()
    return user, project
```

### Alembic Migrations

In your host app's `alembic/env.py`, import `Base` from `hex_fastapi_core` and ensure all your concrete models are imported before running `alembic revision --autogenerate`:

```python
from hex_fastapi_core import Base
import my_app.models  # noqa: F401  (registers concrete tables on Base.metadata)

target_metadata = Base.metadata
```

---

## Running Tests Locally (No Docker Required)

```bash
uv sync --extra dev
uv run pytest
```
