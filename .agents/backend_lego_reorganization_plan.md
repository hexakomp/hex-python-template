# Backend LEGO Architecture Reorganization Plan (Pragmatic / Lean Edition)

**Target Project:** `hex-python-template` (`hex-fastapi-core`)  
**Reference Architecture:** [`hexakomp/hex-flutter-template`](https://github.com/hexakomp/hex-flutter-template) (`.agents/frontend_lego_reorganization_plan.md`)  
**Location:** `.agents/backend_lego_reorganization_plan.md`  
**Status:** Proposed Implementation Plan (Ready for Review)

---

## 1. Executive Summary & Core Principles

This plan adapts the **LEGO Brick Architecture** from `hex-flutter-template` to the Python / async FastAPI + SQLAlchemy 2.0 backend library (`hex-fastapi-core`) and its reference host application (`examples/host_app/`).

Currently, `hex-python-template` has an inverted naming convention compared to `hex-flutter-template`:
- Generic, app-agnostic utilities live in `src/hex_fastapi_core/common/`.
- Domain features (`auth`, `user`) live in `src/hex_fastapi_core/core/`.
- `examples/host_app/` groups files by technical layer (`models.py`, `schemas.py`, `service.py`, `router.py`) rather than by self-contained feature bricks.
- `AuthConfig` and the `get_current_user` placeholder live in `common/` even though they belong to the `auth` feature.

### The Core Rules (Adapted from `hex-flutter-template`)

1. **Keep `core/` Tiny & Domain-Agnostic:**
   - Only generic, app-agnostic tools belong in `core/` (base DB/mixins, generic `LibraryConfig`, `BaseSchema`, `PaginatedResponse`, `BaseCRUDService`, domain `LibraryError` exceptions, and generic `get_db` placeholder).
   - **Never put domain models or feature-specific config/logic** (e.g., `BaseUser`, `AuthConfig`, `get_current_user`, `Item`) in `core/`.
2. **Make Each Feature a Self-Contained Portable Brick (`features/<feature>/`):**
   - Everything a feature needs (models, schemas, services, routers, dependencies, security helpers, feature config) lives inside `features/<feature>/`.
   - Each feature exposes a **public barrel (`__init__.py`)**—the Python equivalent of `<feature>.dart` in `hex-flutter-template`—exporting only its public contracts.
3. **Pragmatic Folder Rule (No Single-File Folders):**
   - **Only create a subfolder when there are 2 or more files of that category.**
   - If a category has only 1 file (e.g., a single `models.py`, `schemas.py`, `service.py`, or `router.py`), place it directly inside `features/<feature>/` (or `core/`). This eliminates deep nesting and folder bloat.
4. **Strict One-Way Dependency Graph & No Global `FastAPI()`:**
   - `core/` must **never** import from `features/`, `examples/`, or `tests/`.
   - `features/<feature>/` may import from `core/` and coordinate with other features via injected services/protocols (e.g., `auth` receives `user_service`).
   - No global `FastAPI()` instance inside `src/hex_fastapi_core/`—only `APIRouter` factories and `register_exception_handlers(app)`.
   - No auto `.env` loading—configuration is always injected explicitly.

---

## 2. Target LEGO Structure Overview

```text
hex-python-template/
├── pyproject.toml
├── README.md                                 # Updated with LEGO structure & Coding Agent Bootstrap Prompt
├── .agents/
│   ├── backend_lego_reorganization_plan.md   # This plan
│   └── skills/
│       └── hex-fastapi-core/                 # Updated SKILL.md & references/api_reference.md
│
├── src/
│   └── hex_fastapi_core/
│       ├── __init__.py                       # Top-level public barrel (__all__ preserved)
│       ├── py.typed                          # PEP 561 marker
│       │
│       ├── core/                             # ONLY generic, app-agnostic foundation (flat: 1 file per concern)
│       │   ├── __init__.py                   # Core barrel
│       │   ├── config.py                     # LibraryConfig (pagination defaults; no AuthConfig)
│       │   ├── crud.py                       # Async stateless BaseCRUDService[ModelT, CreateT, UpdateT]
│       │   ├── database.py                   # Base (AsyncAttrs + DeclarativeBase), IDMixin, TimestampMixin
│       │   ├── dependencies.py               # Generic get_db placeholder
│       │   ├── exceptions.py                 # LibraryError hierarchy + register_exception_handlers(app)
│       │   └── schemas.py                    # BaseSchema, PaginatedResponse[T]
│       │
│       └── features/                         # 100% Portable Feature Bricks
│           ├── __init__.py                   # Features namespace barrel
│           ├── auth/                         # Self-contained Authentication Brick (flat: 1 file per concern)
│           │   ├── __init__.py               # Public barrel (AuthConfig, build_auth_router, dependencies, schemas, security)
│           │   ├── config.py                 # AuthConfig (moved out of common/core)
│           │   ├── dependencies.py           # get_current_user placeholder, build_get_current_user, build_get_current_superuser
│           │   ├── router.py                 # build_auth_router(...)
│           │   ├── schemas.py                # Token, RefreshTokenRequest, PasswordLoginRequest, PinLoginRequest, SignUpResponse
│           │   └── security.py               # Argon2 hashing & PyJWT helpers
│           └── user/                         # Self-contained User Management Brick (flat: 1 file per concern)
│               ├── __init__.py               # Public barrel (BaseUser, UserService, User* schemas, build_user_router)
│               ├── models.py                 # Abstract BaseUser (__abstract__ = True)
│               ├── router.py                 # build_user_router(...)
│               ├── schemas.py                # UserBase, UserCreate, UserUpdate, UserRead
│               └── service.py                # UserService(BaseCRUDService[...])
│
├── examples/
│   └── host_app/                             # Reference Host App demonstrating LEGO feature bricks
│       ├── __init__.py
│       ├── main.py                           # App bootstrap, DB engine/session, FastAPI(), router wiring
│       └── features/
│           ├── __init__.py
│           ├── users/                        # Host User extension brick (2 files -> flat)
│           │   ├── __init__.py               # Exports AppUser, AppUserCreate, AppUserUpdate, AppUserRead
│           │   ├── models.py                 # Concrete AppUser(BaseUser)
│           │   └── schemas.py                # AppUserCreate, AppUserUpdate, AppUserRead
│           └── items/                        # Complete CRUD LEGO Brick Blueprint
│               ├── __init__.py               # Exports Item, ItemCreate/Update/Read, ItemService, build_item_router
│               ├── models.py                 # Concrete Item(IDMixin, TimestampMixin, Base)
│               ├── schemas.py                # ItemCreate, ItemUpdate, ItemRead
│               ├── service.py                # ItemService(BaseCRUDService[...])
│               └── router.py                 # build_item_router(...)
│
└── tests/                                    # Mirrors core/ and features/
    ├── conftest.py                           # Async in-memory SQLite + httpx.AsyncClient fixtures
    ├── core/
    │   └── test_crud_and_exceptions.py       # (or extracted core unit tests)
    └── features/
        ├── test_auth.py                      # Auth brick tests (signup, login, PIN, refresh, logout)
        ├── test_user.py                      # User brick tests (CRUD, hashing, permissions)
        └── test_entity_extension.py          # Host LEGO brick extension tests (items)
```

---

## 3. Detailed File Mapping Table

| Current Path | Target Path | Rationale / Folder Rule |
| :--- | :--- | :--- |
| **Library Core (`common/` -> `core/`)** | | |
| `src/hex_fastapi_core/common/__init__.py` | `src/hex_fastapi_core/core/__init__.py` | Generic foundation barrel (excludes `AuthConfig` & `get_current_user`). |
| `src/hex_fastapi_core/common/config.py` | `src/hex_fastapi_core/core/config.py` | Keeps `LibraryConfig` (generic pagination settings). `AuthConfig` moves to `features/auth/config.py`. |
| `src/hex_fastapi_core/common/crud.py` | `src/hex_fastapi_core/core/crud.py` | Generic `BaseCRUDService`. Flat in `core/`. |
| `src/hex_fastapi_core/common/database.py` | `src/hex_fastapi_core/core/database.py` | Generic `Base`, `IDMixin`, `TimestampMixin`. Flat in `core/`. |
| `src/hex_fastapi_core/common/dependencies.py` | `src/hex_fastapi_core/core/dependencies.py` | Keeps generic `get_db` placeholder. `get_current_user` placeholder moves to `features/auth/dependencies.py`. |
| `src/hex_fastapi_core/common/exceptions.py` | `src/hex_fastapi_core/core/exceptions.py` | Generic `LibraryError` hierarchy & `register_exception_handlers`. Flat in `core/`. |
| `src/hex_fastapi_core/common/schemas.py` | `src/hex_fastapi_core/core/schemas.py` | Generic `BaseSchema`, `PaginatedResponse`. Flat in `core/`. |
| **Library Features (`core/` -> `features/`)** | | |
| `src/hex_fastapi_core/core/__init__.py` | `src/hex_fastapi_core/features/__init__.py` | Exports `auth`, `user`. |
| `src/hex_fastapi_core/core/auth/*` | `src/hex_fastapi_core/features/auth/*` | Portable Auth LEGO brick + new `config.py` for `AuthConfig`. |
| `src/hex_fastapi_core/core/user/*` | `src/hex_fastapi_core/features/user/*` | Portable User LEGO brick. |
| **Top-Level Package Barrel** | | |
| `src/hex_fastapi_core/__init__.py` | `src/hex_fastapi_core/__init__.py` | Updated internal imports (`core.*`, `features.*`); public `__all__` preserved for seamless host usage. |
| **Reference Host App (`examples/host_app/`)** | | |
| `examples/host_app/main.py` | `examples/host_app/main.py` | Imports from `examples.host_app.features.users` and `examples.host_app.features.items`. |
| `examples/host_app/models.py` (split) | `examples/host_app/features/users/models.py` & `.../items/models.py` | Separates User extension from Item domain brick. |
| `examples/host_app/schemas.py` (split) | `examples/host_app/features/users/schemas.py` & `.../items/schemas.py` | Separates User schemas from Item schemas. |
| `examples/host_app/service.py` | `examples/host_app/features/items/service.py` | Item service lives inside `items` brick. |
| `examples/host_app/router.py` | `examples/host_app/features/items/router.py` | Item router lives inside `items` brick. |
| *(new barrels)* | `examples/host_app/features/users/__init__.py` & `.../items/__init__.py` | Public barrels for each host feature brick. |
| **Tests (`tests/`)** | | |
| `tests/test_auth.py` | `tests/features/test_auth.py` | Mirrors `features/auth/`. |
| `tests/test_user.py` | `tests/features/test_user.py` | Mirrors `features/user/`. |
| `tests/test_entity_extension.py` | `tests/features/test_entity_extension.py` | Mirrors `examples/host_app/features/items/`. |
| *(new/extracted)* | `tests/core/test_core.py` | Unit tests for `BaseCRUDService`, `LibraryConfig`, and `register_exception_handlers`. |
| **Cleanup** | | |
| `src/hex_fastapi_core/common/` | *Deleted after migration* | Replaced by `core/`. |
| `examples/host_app/{models,schemas,service,router}.py` | *Deleted after migration* | Replaced by `examples/host_app/features/{users,items}/`. |

---

## 4. Step-by-Step Implementation Execution Plan

### Step 1: Create Target Directory Structure
Create the new directories in `src/hex_fastapi_core/`, `examples/host_app/`, and `tests/`, adhering strictly to the **No Single-File Folders** rule:
- `src/hex_fastapi_core/core/`
- `src/hex_fastapi_core/features/auth/`
- `src/hex_fastapi_core/features/user/`
- `examples/host_app/features/users/`
- `examples/host_app/features/items/`
- `tests/core/` and `tests/features/`

### Step 2: Establish Tiny Domain-Agnostic `core/`
1. Move `crud.py`, `database.py`, `exceptions.py`, and `schemas.py` from `common/` to `src/hex_fastapi_core/core/`.
2. Split `config.py`:
   - Keep `LibraryConfig` (pagination defaults `default_page_size`, `max_page_size`) in `src/hex_fastapi_core/core/config.py`—removing the `auth: AuthConfig` coupling from `core/` (or making `LibraryConfig` purely pagination/core settings so `core/` has zero imports from `features/`).
   - Move `AuthConfig` and `ALLOWED_JWT_ALGORITHMS` to `src/hex_fastapi_core/features/auth/config.py`.
3. Split `dependencies.py`:
   - Keep `get_db` placeholder in `src/hex_fastapi_core/core/dependencies.py`.
   - Move `get_current_user` placeholder to `src/hex_fastapi_core/features/auth/dependencies.py`.
4. Create `src/hex_fastapi_core/core/__init__.py` exporting only generic symbols.

### Step 3: Migrate Feature Bricks (`features/auth/` & `features/user/`)
1. Move `src/hex_fastapi_core/core/user/*` -> `src/hex_fastapi_core/features/user/` and update imports to `hex_fastapi_core.core.*`.
2. Move `src/hex_fastapi_core/core/auth/*` -> `src/hex_fastapi_core/features/auth/`, add `config.py` (`AuthConfig`), update imports to `hex_fastapi_core.core.*` and `hex_fastapi_core.features.user.*`.
3. Create `src/hex_fastapi_core/features/__init__.py` and verify each feature's `__init__.py` acts as a clean public barrel.
4. Update `src/hex_fastapi_core/__init__.py` to re-export all public symbols from `core` and `features` (keeping top-level imports like `from hex_fastapi_core import AuthConfig, Base, BaseUser, ...` 100% intact).
5. Delete the obsolete `src/hex_fastapi_core/common/` directory and old `src/hex_fastapi_core/core/auth/` & `src/hex_fastapi_core/core/user/` subdirectories.

### Step 4: Reorganize `examples/host_app/` into LEGO Feature Bricks
1. Create `examples/host_app/features/users/` with `models.py` (`AppUser`), `schemas.py` (`AppUserCreate`, `AppUserUpdate`, `AppUserRead`), and `__init__.py` barrel.
2. Create `examples/host_app/features/items/` with `models.py` (`Item`), `schemas.py` (`ItemCreate`, `ItemUpdate`, `ItemRead`), `service.py` (`ItemService`), `router.py` (`build_item_router`), and `__init__.py` barrel.
3. Update `examples/host_app/main.py` to import from `examples.host_app.features.users` and `examples.host_app.features.items`.
4. Delete the old horizontal files (`examples/host_app/models.py`, `schemas.py`, `service.py`, `router.py`).

### Step 5: Reorganize `tests/`
1. Move `tests/test_auth.py`, `tests/test_user.py`, and `tests/test_entity_extension.py` into `tests/features/`.
2. Add `tests/core/test_core.py` covering `BaseCRUDService`, `LibraryConfig`, and `register_exception_handlers` directly.
3. Update all imports in `tests/conftest.py` and test files to reference the new `examples.host_app.features.*` and `hex_fastapi_core.{core,features}.*` paths.

### Step 6: Update the `@[.agents/skills/hex-fastapi-core]` Skill
Update both `.agents/skills/hex-fastapi-core/SKILL.md` and `.agents/skills/hex-fastapi-core/references/api_reference.md`:
1. **`SKILL.md`**:
   - Update **Repository Layout & Import Rules**:
     - Document `src/hex_fastapi_core/core/` (domain-agnostic foundation) and `src/hex_fastapi_core/features/` (`auth`, `user` portable bricks).
     - Document `examples/host_app/features/` (`users`, `items`) as the LEGO feature-brick reference.
     - Document `tests/core/` and `tests/features/`.
     - Update one-way import invariant: `core` must not import `features`, `examples`, or `tests`; `features` must not import `examples` or `tests`.
     - Add the **Pragmatic Folder Rule (No Single-File Folders)**: only create a subfolder inside a feature when 2+ files of that category exist.
   - Update **Using `hex_fastapi_core` in a Host App**:
     - Show the feature-first LEGO layout (`app/features/<entity>/` with `__init__.py` barrel, `models.py`, `schemas.py`, `service.py`, `router.py`) instead of flat layer files.
     - Link to `examples/host_app/main.py` and `examples/host_app/features/items/`.
2. **`references/api_reference.md`**:
   - Rename section `## Common (hex_fastapi_core.common)` -> `## Core (hex_fastapi_core.core)`.
   - Move `AuthConfig` and `get_current_user` documentation under `## Feature: Auth (hex_fastapi_core.features.auth)`.
   - Rename `## Core User (hex_fastapi_core.core.user)` -> `## Feature: User (hex_fastapi_core.features.user)`.
   - Note that all public symbols remain re-exported at top-level `hex_fastapi_core`.

### Step 7: Update `README.md`
Update `README.md` to match the clarity and onboarding experience of `hex-flutter-template/README.md`:
1. **Architecture Summary**: Replace `common` / `core.user` / `core.auth` bullets with `core` / `features.user` / `features.auth`.
2. **Project Structure Section**: Add a visual `text` tree showing `src/hex_fastapi_core/core/`, `src/hex_fastapi_core/features/`, `examples/host_app/features/`, and `tests/`.
3. **Add Your Own Entities & Business Logic**: Update step 3 ("What to Do Next") to teach creating a new LEGO feature brick (`features/<entity>/` with `__init__.py` barrel, following the **No Single-File Folders** rule and referencing `examples/host_app/features/items/`).
4. **Coding Agent Bootstrap Prompt**: Add a copy-pasteable prompt block (matching `hex-flutter-template/README.md`) for bootstrapping a new FastAPI backend project using `hex-fastapi-core` with the LEGO modular structure.

### Step 8: Validation & Verification
Run the full verification suite after all code, example, test, skill, and README updates:
```bash
uv sync --extra dev
uv run pytest
uv run ruff check .
uv run mypy src
```
Also verify the example app imports cleanly (`uv run python -c "from examples.host_app.main import app; print(app.title)"`).

---

## 5. Portability Verification Checklist (The "LEGO Test")

Every module in `src/hex_fastapi_core/` and `examples/host_app/` must pass this checklist:
- [ ] **Tiny Core:** Is `src/hex_fastapi_core/core/` 100% free of domain/feature concepts (`User`, `AuthConfig`, `get_current_user`, `Item`)?
- [ ] **No Single-File Folders:** Are 1-file categories kept flat inside `core/` and `features/<feature>/` without unnecessary `models/` or `services/` subfolders?
- [ ] **Public Barrel:** Does every `features/<feature>/__init__.py` cleanly export its public contracts (`__all__`)?
- [ ] **Self-Contained Host Bricks:** Can `examples/host_app/features/items/` be copied into a new FastAPI project with only `hex_fastapi_core` as a dependency?
- [ ] **One-Way Imports:** Does `core/` have zero imports from `features/`, `examples/`, or `tests/`?
- [ ] **Skill & Docs Synced:** Do `.agents/skills/hex-fastapi-core/` and `README.md` accurately reflect the new layout, symbols, and LEGO conventions?
