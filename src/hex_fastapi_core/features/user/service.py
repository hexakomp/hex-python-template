"""Async UserService extending BaseCRUDService with password and PIN auth."""

from typing import Any, Generic, TypeVar, cast

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from hex_fastapi_core.core.crud import BaseCRUDService
from hex_fastapi_core.core.exceptions import (
    AlreadyExistsError,
    UnauthorizedError,
    ValidationError,
)
from hex_fastapi_core.features.auth.security import (
    hash_secret,
    hash_secret_async,
    verify_secret_or_dummy_async,
)
from hex_fastapi_core.features.user.models import BaseUser

UserModelT = TypeVar("UserModelT", bound=BaseUser)
UserCreateT = TypeVar("UserCreateT", bound=BaseModel)
UserUpdateT = TypeVar("UserUpdateT", bound=BaseModel)


class UserService(
    BaseCRUDService[UserModelT, UserCreateT, UserUpdateT],
    Generic[UserModelT, UserCreateT, UserUpdateT],
):
    """Stateless async service for user management and credential verification."""

    async def get_by_user_id(self, db: AsyncSession, user_id: str) -> UserModelT | None:
        """Fetch a user by their unique `user_id` string."""
        stmt = self._base_select().where(self.model.user_id == user_id)
        result = await db.execute(stmt)
        return cast(UserModelT | None, result.scalar_one_or_none())

    def _prepare_create_data(
        self,
        obj_in: UserCreateT,
        **extra_fields: Any,
    ) -> dict[str, Any]:
        data = super()._prepare_create_data(obj_in, **extra_fields)
        plain_password = data.pop("password", None)
        plain_pin = data.pop("pin", None)
        if "hashed_password" not in data and plain_password is not None:
            data["hashed_password"] = hash_secret(plain_password)
        if "hashed_pin" not in data and plain_pin is not None:
            data["hashed_pin"] = hash_secret(plain_pin)
        return data

    def _prepare_update_data(
        self,
        obj_in: UserUpdateT,
        **extra_fields: Any,
    ) -> dict[str, Any]:
        data = super()._prepare_update_data(obj_in, **extra_fields)
        if "password" in data:
            plain_password = data.pop("password")
            if "hashed_password" not in data and plain_password is not None:
                data["hashed_password"] = hash_secret(plain_password)
        if "pin" in data:
            plain_pin = data.pop("pin")
            if "hashed_pin" not in data:
                data["hashed_pin"] = hash_secret(plain_pin) if plain_pin is not None else None
        return data

    async def create(
        self,
        db: AsyncSession,
        obj_in: UserCreateT,
        *,
        commit: bool = True,
        **extra_fields: Any,
    ) -> UserModelT:
        """Create a user after ensuring `user_id` is unique."""
        user_id = getattr(obj_in, "user_id", None)
        if user_id is not None and await self.get_by_user_id(db, user_id) is not None:
            raise AlreadyExistsError(f"User with user_id='{user_id}' already exists")

        plain_password = getattr(obj_in, "password", None)
        if "hashed_password" not in extra_fields and plain_password is not None:
            extra_fields["hashed_password"] = await hash_secret_async(plain_password)

        plain_pin = getattr(obj_in, "pin", None)
        if "hashed_pin" not in extra_fields and plain_pin is not None:
            extra_fields["hashed_pin"] = await hash_secret_async(plain_pin)

        return await super().create(db, obj_in, commit=commit, **extra_fields)

    async def update(
        self,
        db: AsyncSession,
        id: Any,
        obj_in: UserUpdateT,
        *,
        commit: bool = True,
        **extra_fields: Any,
    ) -> UserModelT:
        """Partially update a user and rotate token_version on credential/privilege change."""
        instance = await self.get(db, id)
        fields_set = obj_in.model_fields_set
        rotate_tokens = False

        if "password" in fields_set:
            plain_password = getattr(obj_in, "password", None)
            if plain_password is None:
                raise ValidationError("password cannot be null")
            if "hashed_password" not in extra_fields:
                extra_fields["hashed_password"] = await hash_secret_async(plain_password)
            rotate_tokens = True
        elif "password" in extra_fields:
            plain_password = extra_fields["password"]
            if plain_password is None:
                raise ValidationError("password cannot be null")
            if "hashed_password" not in extra_fields:
                extra_fields["hashed_password"] = await hash_secret_async(plain_password)
            rotate_tokens = True

        if "pin" in fields_set:
            plain_pin = getattr(obj_in, "pin", None)
            if "hashed_pin" not in extra_fields:
                extra_fields["hashed_pin"] = (
                    await hash_secret_async(plain_pin) if plain_pin is not None else None
                )
            rotate_tokens = True
        elif "pin" in extra_fields:
            plain_pin = extra_fields["pin"]
            if "hashed_pin" not in extra_fields:
                extra_fields["hashed_pin"] = (
                    await hash_secret_async(plain_pin) if plain_pin is not None else None
                )
            rotate_tokens = True

        if "is_superuser" in extra_fields:
            if extra_fields["is_superuser"] != instance.is_superuser:
                rotate_tokens = True
        elif "is_superuser" in fields_set:
            new_superuser = getattr(obj_in, "is_superuser", None)
            if new_superuser is not None and new_superuser != instance.is_superuser:
                rotate_tokens = True

        if "is_active" in extra_fields:
            if extra_fields["is_active"] != instance.is_active:
                rotate_tokens = True
        elif "is_active" in fields_set:
            new_active = getattr(obj_in, "is_active", None)
            if new_active is not None and new_active != instance.is_active:
                rotate_tokens = True

        if rotate_tokens:
            extra_fields.setdefault("token_version", instance.token_version + 1)

        update_data = self._prepare_update_data(obj_in, **extra_fields)
        for field, value in update_data.items():
            setattr(instance, field, value)
        return await self._persist(db, instance, commit=commit)

    async def authenticate_password(
        self,
        db: AsyncSession,
        user_id: str,
        password: str,
    ) -> UserModelT:
        """Authenticate a user using `user_id` and `password`."""
        user = await self.get_by_user_id(db, user_id)
        hashed = user.hashed_password if user is not None else None
        if not await verify_secret_or_dummy_async(password, hashed) or user is None:
            raise UnauthorizedError("Invalid user_id or password")
        if not user.is_active:
            raise UnauthorizedError("User account is inactive")
        return user

    async def authenticate_pin(
        self,
        db: AsyncSession,
        user_id: str,
        pin: str,
    ) -> UserModelT:
        """Authenticate a user using `user_id` and `pin`."""
        user = await self.get_by_user_id(db, user_id)
        hashed = user.hashed_pin if user is not None else None
        if not await verify_secret_or_dummy_async(pin, hashed) or user is None:
            raise UnauthorizedError("Invalid user_id or PIN")
        if not user.is_active:
            raise UnauthorizedError("User account is inactive")
        return user

    async def set_pin(
        self,
        db: AsyncSession,
        id: Any,
        pin: str | None,
        *,
        commit: bool = True,
    ) -> UserModelT:
        """Set or clear a user's PIN and rotate token_version."""
        user = await self.get(db, id)
        user.hashed_pin = await hash_secret_async(pin) if pin is not None else None
        user.token_version += 1
        return await self._persist(db, user, commit=commit)

    async def revoke_tokens(
        self,
        db: AsyncSession,
        user: UserModelT,
        *,
        commit: bool = True,
    ) -> UserModelT:
        """Invalidate all existing access and refresh tokens for the user."""
        user.token_version += 1
        return await self._persist(db, user, commit=commit)
