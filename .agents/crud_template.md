Build a reusable, extensible **async** Python library for FastAPI + SQLAlchemy 2.0 packaged with `pyproject.toml` (`hatchling`) using a `src/` layout. The library ships foundational `common` utilities and `core` modules (`user`, `auth`) so any host FastAPI application can install it, mount its routers, inject its own async database session and config, and subclass its models, schemas, and services to expand CRUD operations.

Placeholder domain entities (`entity1`, `entity2`) live in `examples/` and `tests/` rather than `src/` so the published library remains clean and domain-agnostic.

### 1. Project Structure
Create the exact directory layout below (replace `my_fastapi_lib` with a clean package namespace):

```text
my-fastapi-lib/
├── pyproject.toml
├── README.md
├── examples/
│   └── host_app/
│       ├── __init__.py
│       ├── main.py              # Complete host app wiring AuthConfig, DB, auth, user, & custom entities
│       ├── models.py            # Concrete User + Entity1/Entity2 subclasses (__tablename__ + custom cols)
│       ├── schemas.py           # Subclassed Create/Update/Read schemas
│       ├── service.py           # Subclassed Entity1Service with custom validation/methods
│       └── router.py            # Custom routes added onto build_entity1_router(...)
├── tests/
│   ├── conftest.py              # Async in-memory SQLite (aiosqlite) + httpx AsyncClient fixtures
│   ├── test_auth.py             # Password login, PIN login, JWT resolution, invalid credentials
│   ├── test_user.py             # User CRUD & pin/password hashing checks
│   └── test_entity_extension.py # Verifies BaseCRUDService + subclassed model/schema/router extension
└── src/
    └── my_fastapi_lib/
        ├── __init__.py          # Clean __all__ public API exports
        ├── py.typed             # PEP 561 marker for downstream type checking
        ├── common/
        │   ├── __init__.py
        │   ├── config.py        # LibraryConfig / AuthConfig Pydantic models (no auto .env loading)
        │   ├── crud.py          # Async stateless BaseCRUDService[ModelT, CreateSchemaT, UpdateSchemaT]
        │   ├── database.py      # SQLAlchemy AsyncAttrs + DeclarativeBase, IDMixin, TimestampMixin
        │   ├── dependencies.py  # Abstract placeholder/protocol dependencies (get_db, get_current_user)
        │   ├── exceptions.py    # Domain exceptions (NotFoundError, UnauthorizedError, AlreadyExistsError) + register_exception_handlers(app)
        │   └── schemas.py       # BaseSchema (from_attributes=True) & generic PaginatedResponse[T]
        └── core/
            ├── __init__.py
            ├── auth/
            │   ├── __init__.py
            │   ├── dependencies.py # build_get_current_user(auth_config, get_db, user_service) factory
            │   ├── router.py       # Factory: build_auth_router(...) for userid+password and userid+pin login
            │   ├── schemas.py      # Token, PasswordLoginRequest, PinLoginRequest
            │   └── security.py     # Password & PIN hashing/verification + JWT creation/decoding helpers
            └── user/
                ├── __init__.py
                ├── models.py       # Abstract BaseUser (__abstract__ = True, user_id, hashed_password, optional hashed_pin, is_active)
                ├── router.py       # Factory: build_user_router(...)
                ├── schemas.py      # UserBase, UserCreate, UserUpdate, UserRead (never exposes hashes)
                └── service.py      # Async UserService(BaseCRUDService[...]) with password & PIN auth methods
```

### 2. Architectural & Design Rules
1. **No Global `FastAPI()` Instance:** Never instantiate `FastAPI()` inside `src/`. Expose `APIRouter` factory functions instead so the host app owns middleware, lifespan, and OpenAPI docs.
2. **Strict One-Way Imports:**
   - `common` must NOT import anything from `core`.
   - `core` may import from `common`, but must NOT import from `examples` or `tests`.
   - `core/auth` and `core/user` may coordinate via injected services/protocols, avoiding circular imports.
3. **Async SQLAlchemy 2.0 Everywhere:**
   - Use `AsyncSession`, `AsyncAttrs`, `select(...)`, and `async def` across all service methods, dependencies, and router endpoints.
   - `Base` in `common/database.py` must inherit from `AsyncAttrs` and `DeclarativeBase`, exposing `Base.metadata` so host apps can wire it directly into their `alembic/env.py`.
4. **Extensible Models (`__abstract__ = True`):**
   - `BaseUser` (and example entity bases) must set `__abstract__ = True` and inherit from `Base`, `IDMixin`, and `TimestampMixin` so host apps can subclass them to define `__tablename__` and add custom columns.
   - Any `ForeignKey` or `relationship` declared on an abstract base model pointing to another extensible table must use `@declared_attr` (or a documented table-name contract) so host subclasses do not break when customizing table names.
5. **Stateless, Overridable Async CRUD:**
   - `BaseCRUDService[ModelT, CreateSchemaT, UpdateSchemaT]` in `common/crud.py` must be **stateless** and accept `model: type[ModelT]` in `__init__` (since Python erases generic `TypeVar`s at runtime).
   - Every CRUD method (`get`, `list`, `create`, `update`, `delete`) must accept `db: AsyncSession` per call.
   - Mutation methods (`create`, `update`, `delete`) must accept `commit: bool = True` — calling `await db.commit()` + `await db.refresh(obj)` when `True`, or `await db.flush()` + `await db.refresh(obj)` when `False` so host apps can compose multiple service calls in a single atomic transaction.
   - `update` must support partial updates via `model_dump(exclude_unset=True)`.
   - `list` must accept `skip`, `limit`, and optional filter/query hooks (e.g., `_base_select()` / `_apply_filters(...)`) that subclasses can override without rewriting pagination logic.
   - Raise domain exceptions from `common/exceptions.py` inside services rather than FastAPI `HTTPException`. Provide `register_exception_handlers(app)` to map them to HTTP responses.
6. **Customizable Router Factories (Safe Dynamic Typing):**
   - Every router factory (e.g., `build_user_router`, and `build_entity_router` in examples) must accept `service`, `get_db`, optional auth dependency (`get_current_user`), `create_schema`, `update_schema`, `read_schema`, and `prefix`.
   - Because FastAPI inspects route parameter annotations at decoration time, router factories must safely bind dynamic schema classes (e.g., via explicit `__annotations__` assignment or typed endpoint builder helpers) so host-subclassed schemas validate properly and render accurately in OpenAPI docs.
7. **Dual Authentication (`userid + password` and `userid + pin`):**
   - `BaseUser` must provide a unique `user_id` (string identifier), `hashed_password`, optional `hashed_pin` (nullable), and `is_active` (`bool = True`).
   - `core/auth/security.py` must provide hashing and verification helpers for both passwords and PINs, plus JWT encode/decode helpers.
   - `core/auth/dependencies.py` must provide a `build_get_current_user(auth_config, get_db, user_service)` factory so `core/auth` can resolve the host app's concrete `User` model from the JWT `sub` claim without knowing the concrete table at import time.
   - `build_auth_router(...)` must support:
     - `POST /login` (or `/login/password`) accepting `PasswordLoginRequest` (`user_id` + `password`).
     - `POST /login/pin` accepting `PinLoginRequest` (`user_id` + `pin`), configurable via an `enable_pin_login: bool = True` flag so host apps can enable/disable either method cleanly.
8. **Configuration Injection:**
   - Do not read `.env` files at import time. Require the host app to pass an `AuthConfig` object (`secret_key`, `algorithm`, `access_token_expire_minutes`) into auth dependencies and router factories.
9. **Packaging & Dev Dependencies:**
   - In `pyproject.toml` (using `hatchling`), include `py.typed`, specify loose minimum runtime bounds (`fastapi>=0.110.0`, `pydantic>=2.0.0`, `sqlalchemy[asyncio]>=2.0.0`, `pyjwt>=2.8.0`, `pwdlib[argon2]>=0.2.0`), and include `[project.optional-dependencies] dev` (`pytest>=8.0.0`, `pytest-asyncio>=0.23.0`, `httpx>=0.27.0`, `aiosqlite>=0.20.0`, `ruff>=0.4.0`, `mypy>=1.10.0`).

### 3. Deliverables
1. Generate all files listed in the project structure with clean, well-typed Python 3.11+ code.
2. Include a comprehensive `README.md` showing:
   - How to install and import the library in a host app.
   - How to wire `Base.metadata` into Alembic for migrations.
   - A walkthrough of `examples/host_app/` demonstrating subclassing `BaseUser` and custom entities, using both `userid + password` and `userid + pin` login, composing multi-step transactions with `commit=False`, and adding custom routes onto a returned router.
3. Include a working async `pytest` test suite in `tests/` using an in-memory `aiosqlite` database verifying auth (password + PIN), user CRUD, transaction atomicity, and custom subclass extension.
