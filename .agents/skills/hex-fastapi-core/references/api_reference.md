# hex-fastapi-core API Reference

All symbols below are re-exported from top-level `hex_fastapi_core` unless noted otherwise.

## Core (`hex_fastapi_core.core`)

### Database (`database.py`)
- `Base(AsyncAttrs, DeclarativeBase)` — shared declarative base; use `Base.metadata` for Alembic.
- `IDMixin` — `id: Mapped[int]` (`primary_key=True, autoincrement=True`).
- `TimestampMixin` — UTC `created_at` and `updated_at` (`DateTime(timezone=True)`).

### Config (`config.py`)
- `LibraryConfig(BaseModel)`: `default_page_size: int = 50` (`1..500`), `max_page_size: int = 200` (`1..1000`, `default <= max`).

### Schemas (`schemas.py`)
- `BaseSchema(BaseModel)` — `ConfigDict(from_attributes=True)`.
- `PaginatedResponse(BaseSchema, Generic[T])` — `items: list[T]`, `total: int`, `skip: int`, `limit: int`.

### Exceptions (`exceptions.py`)
`register_exception_handlers(app)` maps `LibraryError` subclasses to `{"detail": exc.detail}`:
- `LibraryError` -> `400`
- `UnauthorizedError` -> `401` (includes `WWW-Authenticate: Bearer` header)
- `ForbiddenError` -> `403`
- `NotFoundError` -> `404`
- `AlreadyExistsError` -> `409`
- `ValidationError` -> `422`

### CRUD Service (`crud.py`)
`BaseCRUDService(model: type[ModelT], *, max_page_size: int = 200)`:
- `get_optional(db, id) -> ModelT | None`
- `get(db, id) -> ModelT` (raises `NotFoundError`)
- `list(db, *, skip=0, limit=50, **filters) -> tuple[list[ModelT], int]`
- `create(db, obj_in, *, commit=True, **extra_fields) -> ModelT` (maps `IntegrityError` -> `AlreadyExistsError`)
- `update(db, id, obj_in, *, commit=True, **extra_fields) -> ModelT` (uses `model_dump(exclude_unset=True)`)
- `delete(db, id, *, commit=True) -> None` (maps FK `IntegrityError` -> `ValidationError`)
- Hooks: `_base_select()`, `_apply_filters(stmt, **filters)`, `_prepare_create_data(obj_in, **extra_fields)`, `_prepare_update_data(obj_in, **extra_fields)`.

## Feature: User (`hex_fastapi_core.features.user`)

- `BaseUser(IDMixin, TimestampMixin, Base)` (`__abstract__ = True`): `user_id` (`String(100)`, unique, indexed), `hashed_password` (`String(255)`), `hashed_pin` (`String(255) | None`), `is_active` (`bool = True`), `is_superuser` (`bool = False`), `token_version` (`int = 1`).
- Schemas: `UserBase`, `UserCreate` (`password`, optional `pin`), `UserUpdate` (all optional), `UserRead` (`id`, `created_at`, `updated_at`, no hashes).
- `UserService(BaseCRUDService[UserModelT, UserCreateT, UserUpdateT])`:
  - `get_by_user_id(db, user_id) -> UserModelT | None`
  - `create(db, obj_in, *, commit=True, **extra_fields)` — checks duplicate `user_id`, hashes `password`/`pin` via `asyncio.to_thread`.
  - `update(db, id, obj_in, *, commit=True, **extra_fields)` — hashes `password`/`pin`, rotates `token_version` on credential or `is_active`/`is_superuser` change.
  - `authenticate_password(db, user_id, password) -> UserModelT`
  - `authenticate_pin(db, user_id, pin) -> UserModelT`
  - `set_pin(db, id, pin, *, commit=True) -> UserModelT`
  - `revoke_tokens(db, user, *, commit=True) -> UserModelT`
- `build_user_router(*, service, get_db, get_current_user=None, create_schema=UserCreate, update_schema=UserUpdate, read_schema=UserRead, id_type=int, prefix="/users", tags=None, allow_public_registration=True, require_auth=True, default_page_size=50, max_page_size=200)`:
  - `GET /users` (superuser)
  - `GET /users/me` (authenticated user, when `get_current_user` is provided)
  - `POST /users` (public if `allow_public_registration=True`, else superuser)
  - `GET /users/{user_id}`, `PATCH /users/{user_id}`, `DELETE /users/{user_id}` (self or superuser)

## Feature: Auth (`hex_fastapi_core.features.auth`)

- Config (`config.py`): `AuthConfig(BaseModel)` (`secret_key: str` with `min_length=32`, `public_key: str | None = None`, `algorithm: str = "HS256"`, `access_token_expire_minutes: int = 30`, `refresh_token_expire_days: int = 30`).
- Dependencies (`dependencies.py`): `get_current_user` (placeholder), `build_get_current_user(*, auth_config, get_db, user_service)`, `build_get_current_superuser(get_current_user)`.
- Security (`security.py`): `hash_secret`, `verify_secret`, `hash_secret_async`, `verify_secret_async`, `verify_secret_or_dummy_async`, `create_access_token`, `create_refresh_token`, `decode_access_token`, `decode_refresh_token`.
- Schemas: `Token`, `RefreshTokenRequest`, `PasswordLoginRequest`, `PinLoginRequest`, `SignUpResponse[UserReadT]`.
- `build_auth_router(*, auth_config, get_db, user_service, prefix="/auth", tags=None, dependencies=None, create_schema=UserCreate, read_schema=UserRead, enable_signup=True, enable_password_login=True, enable_pin_login=True, enable_refresh_token=True, enable_logout=True)`:
  - `POST /auth/signup` (`201`, returns `SignUpResponse[read_schema]`)
  - `POST /auth/login` (returns `Token`)
  - `POST /auth/login/pin` (returns `Token`)
  - `POST /auth/refresh` (returns `Token`)
  - `POST /auth/logout` (`204`, revokes via `token_version`)
