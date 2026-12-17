"""Host FastAPI application wiring hex_fastapi_core with SQLite."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from examples.host_app.features.items import Item, ItemService, build_item_router
from examples.host_app.features.users import AppUser, AppUserCreate, AppUserRead, AppUserUpdate
from hex_fastapi_core import (
    AuthConfig,
    Base,
    UserService,
    build_auth_router,
    build_get_current_user,
    build_user_router,
    register_exception_handlers,
)


def create_host_app(database_url: str = "sqlite+aiosqlite:///./example_app.db") -> FastAPI:
    engine = create_async_engine(database_url, echo=False)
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

    app = FastAPI(title="Example Host App", lifespan=lifespan)
    register_exception_handlers(app)

    @app.get("/", tags=["health"])
    async def root() -> dict[str, str]:
        return {"message": "Hexbase is running"}

    auth_config = AuthConfig(
        secret_key="change-me-to-a-long-random-secret-key",
        algorithm="HS256",
        access_token_expire_minutes=60,
    )

    user_service = UserService[AppUser, AppUserCreate, AppUserUpdate](AppUser)
    item_service = ItemService(Item)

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
            enable_signup=True,
            enable_password_login=True,
            enable_pin_login=True,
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

    item_router = build_item_router(
        service=item_service,
        get_db=get_db,
        get_current_user=get_current_user,
    )

    @item_router.get("/health/ping", tags=["items"])
    async def items_ping(_user: AppUser = Depends(get_current_user)) -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(item_router)
    return app


app = create_host_app()
