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
uv add "hex-fastapi-core @ git+https://github.com/<your-org>/hex-python-template.git@v0.1.0"

# Using pip
pip install "hex-fastapi-core @ git+https://github.com/<your-org>/hex-python-template.git@v0.1.0"
```

Or add it to your host app's `pyproject.toml`:

```toml
dependencies = [
    "hex-fastapi-core @ git+https://github.com/<your-org>/hex-python-template.git@v0.1.0",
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

## Wiring & Running Your Own Host App

Use [`examples/host_app/`](examples/host_app/) as a reference when building your own separate FastAPI application:

1. **Subclass `BaseUser` and feature models** (`examples/host_app/models.py`):
   - Set `__tablename__` and add custom columns (`full_name`, `priority`, etc.).
   - Use `@declared_attr` for foreign keys on abstract base models.
2. **Subclass schemas and `BaseCRUDService`** (`examples/host_app/schemas.py`, `examples/host_app/service.py`):
   - Add custom fields to `AppUserCreate` / `AppUserRead` and custom validation to `ItemService`.
3. **Create the FastAPI app and wire dependencies** (`examples/host_app/main.py`):
   - Create an async SQLAlchemy engine (`create_async_engine`) and `async_sessionmaker` yielding `AsyncSession` via a `get_db` dependency.
   - Create the `FastAPI` instance and call `register_exception_handlers(app)`.
   - Configure `AuthConfig` (use a strong `secret_key` loaded from environment variables in production).
   - Instantiate `UserService(AppUser)` and any custom services.
   - Build `get_current_user = build_get_current_user(auth_config=..., get_db=..., user_service=...)`.
   - Include `build_auth_router(...)`, `build_user_router(...)`, and your custom routers.
   - Attach extra routes directly onto any returned `APIRouter` if needed.
4. **Atomic multi-step transactions**:
   - Pass `commit=False` to `service.create(...)`, `service.update(...)`, or `service.delete(...)` to `flush()` without committing, then call `await db.commit()` once all steps succeed.
5. **Run your own host app with Uvicorn** (replace `<your_app_package>` with your project's Python package, e.g. `src.main:app` or `app.main:app`):

```bash
# Development (auto-reload)
python -m uvicorn <your_app_package>.main:app --reload

# Production / custom host & port
python -m uvicorn <your_app_package>.main:app --host 0.0.0.0 --port 8000
```

Once running, open the interactive API documentation at `http://127.0.0.1:8000/docs`.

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
