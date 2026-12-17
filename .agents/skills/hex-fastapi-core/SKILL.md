---
name: hex-fastapi-core
description: >-
  Guide for understanding, using, and extending the hex-fastapi-core
  (hex-python-template) async FastAPI + SQLAlchemy 2.0 library. Use when
  building host applications with hex_fastapi_core, adding models/schemas/services/routers,
  wiring dual password/PIN JWT authentication, or modifying and testing this repository.
---

# hex-fastapi-core

Reusable, extensible **async** FastAPI + SQLAlchemy 2.0 core library (`src/hex_fastapi_core/`, Python 3.11+, `hatchling`) organized with a **LEGO Modular Architecture**. Provides a tiny, domain-agnostic `core` foundation and self-contained `features` bricks (`user`, `auth`) without a global `FastAPI()` instance—host apps own `FastAPI()`, `AsyncSession`, and `AuthConfig`, and extend the library by subclassing models, schemas, and services.

For full symbol signatures, config fields, exception HTTP mappings, and router endpoints, see [api_reference.md](./references/api_reference.md).

## Repository Layout & Import Rules

- `src/hex_fastapi_core/core/`: Tiny, domain-agnostic foundation (`Base`, `IDMixin`, `TimestampMixin`, `LibraryConfig`, `BaseSchema`, `PaginatedResponse`, `BaseCRUDService`, domain exceptions, `register_exception_handlers`, `get_db`).
- `src/hex_fastapi_core/features/user/`: Self-contained User brick (`BaseUser`, `UserCreate`/`UserUpdate`/`UserRead`, `UserService`, `build_user_router`).
- `src/hex_fastapi_core/features/auth/`: Self-contained Auth brick (`AuthConfig`, `build_auth_router`, `build_get_current_user`, `build_get_current_superuser`, Argon2 hashing & PyJWT helpers, auth schemas).
- `examples/host_app/`: Reference host app organized into LEGO feature bricks (`main.py`, `features/users/`, `features/items/`).
- `tests/`: Async `pytest` suite (`tests/core/` and `tests/features/`) using in-memory `aiosqlite` + `httpx.AsyncClient`.

**Architectural invariants (must preserve when editing `src/`):**
1. **No global `FastAPI()`** inside `src/`—expose `APIRouter` factories only.
2. **Tiny `core/` & one-way imports:** `core` must not import `features`, `examples`, or `tests`; `features` must not import `examples` or `tests`. Never put domain models or feature config (`BaseUser`, `AuthConfig`) in `core/`.
3. **Pragmatic Folder Rule (No Single-File Folders):** Only create a subfolder inside a feature when there are 2+ files of that category; keep 1-file categories (`models.py`, `schemas.py`, `service.py`, `router.py`) flat inside the feature directory with a public `__init__.py` barrel.
4. **No auto `.env` loading:** configuration (`AuthConfig`, `LibraryConfig`) is always injected explicitly.
5. **Async everywhere:** `AsyncSession`, `AsyncAttrs`, `select(...)`, and `asyncio.to_thread` for Argon2 hashing/verification.

## Using `hex_fastapi_core` in a Host App

Follow the LEGO feature-brick pattern in [examples/host_app/](../../../examples/host_app/main.py) (see [examples/host_app/features/items/](../../../examples/host_app/features/items/__init__.py) for a copy-pasteable CRUD brick):

### 1. Define Models
- Subclass `BaseUser` for the user table (set `__tablename__`, add custom columns).
- Subclass `IDMixin, TimestampMixin, Base` for domain entities.
- If creating an abstract entity (`__abstract__ = True`) with a `ForeignKey` to another extensible table, wrap the FK column in `@declared_attr`.
- For Alembic migrations, import `Base` and all concrete models in `alembic/env.py` and set `target_metadata = Base.metadata`.

### 2. Define Schemas
- Subclass `BaseSchema` (sets `model_config = ConfigDict(from_attributes=True)`) for entity `Create`, `Update`, and `Read` schemas.
- Subclass `UserCreate`, `UserUpdate`, and `UserRead` if you added columns to `BaseUser`.
- Wrap list responses in `PaginatedResponse[YourReadSchema]`.

### 3. Implement Services
- Subclass `BaseCRUDService[ModelT, CreateSchemaT, UpdateSchemaT]` and pass the concrete model class to `__init__` (e.g., `ItemService(Item)` or `UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)`).
- Every method accepts `db: AsyncSession` per call.
- Pass `commit=False` on `create`/`update`/`delete` to run `flush()` + `refresh()` instead of `commit()`, allowing multiple service calls in one atomic transaction.
- Override `_base_select()`, `_apply_filters()`, `_prepare_create_data()`, or `_prepare_update_data()` instead of rewriting pagination or error mapping.
- Raise domain exceptions (`NotFoundError`, `AlreadyExistsError`, `ValidationError`, `UnauthorizedError`, `ForbiddenError`) rather than `HTTPException`.

### 4. Wire Auth, Routers & Exception Handlers
1. Create `AuthConfig(secret_key=...)` (`secret_key` requires `min_length=32`; `public_key` is required when `algorithm` starts with `RS` or `ES`).
2. Provide an async `get_db` generator yielding `AsyncSession`.
3. Build `get_current_user = build_get_current_user(auth_config=..., get_db=..., user_service=...)` (and optionally `build_get_current_superuser(get_current_user)`).
4. Call `register_exception_handlers(app)` on the `FastAPI` instance so `LibraryError` subclasses map to JSON HTTP responses.
5. Mount `build_auth_router(...)`, `build_user_router(...)`, and any host routers. Pass subclassed `create_schema`, `update_schema`, `read_schema` so endpoint `__annotations__` bind your schemas for validation and OpenAPI docs.
6. Add custom routes directly onto a returned `APIRouter` (e.g., `@item_router.get("/health/ping")`) before `app.include_router(...)`.

## Critical Behaviors & Gotchas

- **Token revocation via `token_version`:** `UserService.update` automatically increments `token_version` whenever `password`, `pin`, `is_active`, or `is_superuser` changes. `set_pin` and `revoke_tokens` (used by `POST /auth/logout`) also increment it. Both `build_get_current_user` and `/auth/refresh` reject tokens whose `token_version` does not match the DB user.
- **Null password guard:** `UserService.update` raises `ValidationError` if `password` is explicitly passed as `None`. Setting `pin=None` clears `hashed_pin`.
- **User router privilege guards:** With `allow_public_registration=True`, `POST /users` forces `is_superuser=False, is_active=True`. On `PATCH /users/{user_id}`, non-superusers cannot modify `is_superuser` or `is_active` (`ForbiddenError`).
- **Pagination defaults:** `BaseCRUDService.list` returns `(items, total)`, validates `skip >= 0` and `limit >= 1`, clamps `limit` to `max_page_size` (default `200`), and orders by primary key ascending if no `order_by` clause is present.

## Verification

Run the test suite, linter, and strict type checker after changes:

```bash
uv sync --extra dev
uv run pytest
uv run ruff check .
uv run mypy src
```
