# Project: Hexagon FastAPI Foundation

You are a senior Python backend architect and experienced FastAPI engineer.

Your task is to design and implement a reusable, production-oriented FastAPI backend foundation named **Hexagon FastAPI Foundation**.

This foundation will be reused as the starting point for multiple small-business applications. It must be maintainable, modular, secure, database-independent where practical, easy to extend, and suitable for long-term development.

Do not create a tutorial project or a minimal demonstration API. Build a properly structured, tested, reusable backend template following established FastAPI engineering practices.

---

# 1. Architectural References and Principles

Use the following established projects as architectural and engineering references:

1. Official FastAPI Full Stack Template:
   https://github.com/fastapi/full-stack-fastapi-template

   Study its:
   - Configuration management
   - Security conventions
   - Testing practices
   - Application setup
   - Dependency management
   - CI/CD and code quality practices

2. Fastro / Benav Labs FastAPI Boilerplate:
   https://github.com/benavlabs/FastAPI-boilerplate

   Study its:
   - Modular application organization
   - Feature-oriented architecture
   - Separation of application and infrastructure
   - SQLAlchemy 2.0 conventions
   - Repository and service organization
   - Migration practices

These repositories are references, not codebases to copy wholesale.

Do not introduce unnecessary dependencies or architectural complexity simply because the reference projects use them.

The resulting implementation must be tailored to the requirements below.

# 2. Technology Stack

Use the following technologies:

| Component | Technology |
|---|---|
| Language | Python 3.12+ |
| Backend framework | FastAPI |
| ORM | SQLAlchemy 2.0 direct ORM |
| Data validation | Pydantic v2 |
| Configuration | Pydantic Settings |
| Database migration | Alembic |
| Database access | Synchronous SQLAlchemy |
| Testing | Pytest |
| Code formatting/linting | Ruff |
| Type checking | MyPy or Pyright |
| API documentation | OpenAPI / Swagger |
| Environment configuration | python-dotenv / Pydantic Settings |
| Package management | pyproject.toml |
| Runtime | Native Python |

Use modern SQLAlchemy 2.0 syntax:

- `DeclarativeBase`
- `Mapped[]`
- `mapped_column()`
- `select()`
- `Session`
- `sessionmaker`

Do not use legacy SQLAlchemy ORM query patterns.

Use synchronous database operations throughout the initial implementation. Do not introduce `AsyncSession`, async database drivers or async repositories.

# 3. Project Architecture

Implement a modular monolith with feature-oriented modules and clear separation of responsibilities.

Use this directory structure as the starting point:

    hexagon-fastapi/
    │
    ├── app/
    │   ├── __init__.py
    │   ├── main.py
    │   │
    │   ├── core/
    │   │   ├── __init__.py
    │   │   ├── config.py
    │   │   ├── security.py
    │   │   ├── exceptions.py
    │   │   ├── exception_handlers.py
    │   │   ├── logging.py
    │   │   └── dependencies.py
    │   │
    │   ├── infrastructure/
    │   │   ├── __init__.py
    │   │   └── database/
    │   │       ├── __init__.py
    │   │       ├── base.py
    │   │       ├── session.py
    │   │       └── types.py
    │   │
    │   ├── common/
    │   │   ├── __init__.py
    │   │   ├── schemas.py
    │   │   ├── pagination.py
    │   │   └── responses.py
    │   │
    │   ├── modules/
    │   │   ├── __init__.py
    │   │   └── items/
    │   │       ├── __init__.py
    │   │       ├── models.py
    │   │       ├── schemas.py
    │   │       ├── repository.py
    │   │       ├── service.py
    │   │       └── routes.py
    │   │
    │   ├── integrations/
    │   │   └── llm/
    │   │       ├── __init__.py
    │   │       ├── interfaces.py
    │   │       ├── schemas.py
    │   │       ├── service.py
    │   │       └── providers/
    │   │           └── __init__.py
    │   │
    │   └── api/
    │       ├── __init__.py
    │       └── router.py
    │
    ├── alembic/
    │   ├── env.py
    │   └── versions/
    │
    ├── tests/
    │   ├── conftest.py
    │   ├── test_health.py
    │   └── modules/
    │       └── test_items.py
    │
    ├── scripts/
    ├── docs/
    ├── .env.example
    ├── .gitignore
    ├── alembic.ini
    ├── pyproject.toml
    ├── README.md
    └── AGENTS.md

You may add files where technically necessary, but do not unnecessarily complicate the structure.

# 4. Configuration Management

Implement centralized configuration using Pydantic Settings.

Requirements:

- Read environment variables.
- Support `.env` files.
- Environment variables must override `.env` values.
- Provide sensible development defaults.
- Never commit real credentials.
- Validate required production settings.
- Separate development and production behavior where appropriate.

Include settings for:

- Application name
- Application version
- Environment
- Debug mode
- API prefix
- Database URL
- CORS allowed origins
- JWT secret
- JWT algorithm
- Access token expiration
- Log level
- LLM provider configuration (optional)

Provide a complete `.env.example`.

Do not hardcode database credentials, secrets or provider API keys.

# 5. Database Architecture

Support three databases:

1. SQLite
2. MySQL / MariaDB
3. PostgreSQL

Database selection must be controlled through `DATABASE_URL`.

Examples:

SQLite:
    sqlite:///./app.db

MySQL:
    mysql+pymysql://user:password@localhost:3306/database

PostgreSQL:
    postgresql+psycopg://user:password@localhost:5432/database

Requirements:

- Use synchronous SQLAlchemy 2.0.
- Implement one centralized engine and session factory.
- Use a request-scoped session dependency.
- Configure SQLite connection arguments correctly.
- Ensure connections and sessions are properly closed.
- Use appropriate connection pool settings for production databases.
- Avoid database-specific logic in business services.
- Keep database-specific operations isolated when necessary.

Use a declarative SQLAlchemy base class.

Provide common model conventions for:

- Primary keys
- Created timestamps
- Updated timestamps
- Optional soft deletion, only where required

Do not automatically impose soft deletion on every table.

Use timezone-aware UTC timestamps consistently.

Do not add redundant indexes where primary keys and unique constraints already create indexes.

# 6. Database Migration with Alembic

Alembic is mandatory.

Requirements:

- Configure Alembic to use the application's database configuration.
- Configure SQLAlchemy metadata for autogeneration.
- Ensure all application models are imported into migration metadata.
- Support SQLite, MySQL/MariaDB and PostgreSQL migrations.
- Provide migration commands in README.
- Never automatically modify production schemas at application startup.
- Do not implement custom column migration utilities as a replacement for Alembic.

Provide an initial migration for the demonstration Item model.

Test migration generation and application against supported databases where practical.

Document any database-specific migration limitations.

# 7. Repository Layer

Implement a reusable generic repository pattern using SQLAlchemy 2.0.

The base repository should provide common operations:

- get_by_id
- get_all
- create
- update
- delete
- exists
- count

Requirements:

- Use Python generics and appropriate typing.
- Use SQLAlchemy `select()` statements.
- Keep repositories focused on database access.
- Do not put business rules inside repositories.
- Support pagination.
- Allow feature-specific repositories to extend the base repository.
- Avoid creating an overly abstract repository framework.

Use `flush()` where appropriate so services can obtain generated IDs without forcing transaction commits.

Repositories must not commit transactions.

# 8. Service Layer and Transaction Management

The service layer owns business logic and transaction boundaries.

Requirements:

- Services receive repositories or database sessions through explicit dependencies.
- Implement business validation in services.
- Services control commits and rollbacks.
- Use `flush()` for intermediate database operations.
- Commit at the appropriate business-operation boundary.
- Roll back when a transaction fails.
- Avoid commits inside repositories.
- Avoid commits inside route handlers.
- Do not expose SQLAlchemy models directly as API responses.

Keep services independent of FastAPI request and response objects wherever practical.

Business services should be reusable from APIs, scheduled tasks and future background processing.

# 9. Pydantic Schemas and API Conventions

Use Pydantic v2.

Requirements:

- Separate Create, Update and Response schemas.
- Use `ConfigDict(from_attributes=True)` where appropriate.
- Support camelCase JSON aliases.
- Use snake_case internally in Python.
- Accept and return camelCase JSON field names.
- Ensure alias behavior is consistent in OpenAPI documentation.
- Use `model_dump()` appropriately.
- Use `model_dump(exclude_unset=True)` for PATCH operations.
- Validate incoming data.
- Do not expose sensitive model fields in response schemas.

Implement a consistent API response convention.

Do not unnecessarily wrap every response in multiple nested objects. Document the chosen response format.

Implement standard pagination:

- page
- pageSize
- total
- items

Use reasonable pagination limits and prevent unbounded data retrieval.

# 10. API Routing

Use a centralized API router.

Requirements:

- Version API routes using `/api/v1`.
- Separate route files by feature.
- Keep route handlers thin.
- Use dependency injection.
- Use appropriate HTTP status codes.
- Use correct request and response schemas.
- Include API tags and descriptions.
- Enable Swagger documentation in development.
- Make production documentation configurable.

Implement:

    GET /api/v1/health

The health endpoint should return:

- Application status
- Application version
- Environment
- Database connectivity status

Do not expose secrets, connection strings or sensitive infrastructure information.

If the database is unavailable, the health endpoint should report an unhealthy/degraded state and return an appropriate status code.

# 11. Demonstration CRUD Module

Implement a complete demonstration module named `items`.

Fields:

- id
- name
- description
- is_active
- created_at
- updated_at

Implement:

- Create item
- Get item by ID
- List items with pagination
- Update item
- Delete item

Use the complete flow:

Route → Service → Repository → Database

Include:

- SQLAlchemy model
- Pydantic schemas
- Repository
- Service
- Routes
- Alembic migration
- Pytest tests

This module serves as the example for future feature development.

Do not implement the CRUD operations directly inside route handlers.

# 12. Security Foundation

Implement a sensible security foundation without building an unnecessarily complex authentication platform.

Include:

- Password hashing using a modern secure password-hashing library.
- JWT access token utilities.
- Token validation.
- Configurable token expiry.
- Authentication dependency hooks.
- Authorization dependency hooks for future role-based access control.
- CORS configuration from settings.
- Safe error responses.
- Input validation.
- No exposure of secrets in logs.

Do not create default admin accounts or hardcoded passwords.

Authentication routes and user management can be optional modules, but the security foundation must be ready for future implementation.

Do not introduce a complex permissions framework unless it is genuinely needed.

# 13. Exception Handling and Logging

Implement centralized exception handling.

Include:

- Application-specific exceptions.
- Validation error handling.
- Database error handling.
- HTTP exception handling.
- Unexpected exception handling.

Requirements:

- Return consistent JSON error responses.
- Do not expose stack traces in production responses.
- Log unexpected exceptions with tracebacks internally.
- Avoid leaking database credentials or secrets.
- Use Python standard logging with a configurable log level.
- Keep logging configuration centralized.

Include a request correlation ID mechanism if practical.

# 14. LLM Integration Architecture

The application must be ready for future AI/LLM integration.

Do not tightly couple the application to OpenAI or any single LLM provider.

Create a provider-independent interface.

The LLM integration should eventually support:

- OpenAI-compatible APIs.
- OpenAI.
- Local Ollama deployments.
- Other providers through adapters.
- Configurable model selection.
- Structured JSON responses.
- Pydantic-based output validation.
- Provider-specific error handling.
- Timeouts and retry policies where appropriate.
- Token usage and model metadata tracking.

The initial implementation should provide:

- Provider interface or protocol.
- Common request and response schemas.
- LLM service abstraction.
- Provider adapter registration mechanism.
- Configuration structure.

Do not make external LLM calls during initial application startup.

Do not require an API key to run the foundation.

Do not implement an unnecessary agent framework, vector database, RAG pipeline or orchestration engine in this initial task.

Important business rule:

LLM-generated data must never be written directly into business tables.

The intended future flow is:

    User Input / Document
            ↓
    LLM Provider
            ↓
    Structured JSON Output
            ↓
    Pydantic Validation
            ↓
    Business Validation
            ↓
    Human Approval
            ↓
    Existing Application Service
            ↓
    Database

Preserve this separation in the architecture.

# 15. Testing Requirements

Use Pytest.

Create a complete testing foundation.

Include:

- Test client configuration.
- Dependency overrides.
- Isolated database fixtures.
- CRUD tests.
- Service tests.
- Repository tests where appropriate.
- Health endpoint tests.
- Validation tests.
- Error-handling tests.
- Configuration tests.

For SQLite in-memory tests:

- Use `StaticPool` where necessary.
- Configure SQLite correctly.
- Ensure tests use an isolated database.
- Roll back or clean up between tests.
- Do not use the production database.

Test:

- Successful creation.
- Duplicate or invalid data where applicable.
- Retrieval.
- Pagination.
- Updates.
- Partial PATCH updates.
- Deletion.
- Missing records.
- Database failure handling.

Provide optional integration-test configuration for MySQL and PostgreSQL.

Do not claim MySQL/PostgreSQL compatibility merely because SQLAlchemy supports them. Document which tests have actually been run.

# 16. Code Quality and Developer Experience

Configure Ruff for linting and formatting.

Configure MyPy or Pyright for type checking.

Use:

- Type annotations.
- Clear function signatures.
- Descriptive names.
- Small, focused modules.
- Consistent import conventions.
- Dependency pinning or controlled version ranges.
- A reproducible development environment.

Use `pyproject.toml` for project configuration.

Provide a sensible `.gitignore`.

Do not introduce unnecessary dependencies.

Do not use wildcard imports.

Avoid circular imports.

Ensure that the application starts cleanly from a native Python environment.

# 17. Native Runtime and Deployment

Docker is NOT required.

The foundation must run directly on a Linux or Windows host.

Provide instructions for:

- Creating a Python virtual environment.
- Installing dependencies.
- Configuring `.env`.
- Running Alembic migrations.
- Starting the FastAPI server.
- Running tests.
- Running lint and type checks.

Use Uvicorn as the ASGI server.

Document a production startup command using multiple workers only where appropriate.

Do not create Dockerfiles or Docker Compose files unless explicitly requested later.

Do not require Redis, PostgreSQL, MySQL or other external services just to start the application. SQLite must be sufficient for the initial demonstration.

# 18. Documentation

Create a comprehensive README.md containing:

1. Project overview.
2. Architecture explanation.
3. Technology stack.
4. Directory structure.
5. Installation instructions.
6. Environment configuration.
7. Database configuration examples.
8. Alembic migration instructions.
9. Starting the application.
10. API documentation access.
11. Running tests.
12. Code quality commands.
13. How to add a new feature module.
14. How to add a new database model.
15. How to add a new LLM provider.
16. Production deployment considerations.

Create `AGENTS.md` with instructions for future AI coding agents.

The AGENTS.md must explain:

- Architecture rules.
- Naming conventions.
- Database conventions.
- Repository/service responsibilities.
- Pydantic schema conventions.
- Transaction rules.
- Testing requirements.
- Migration requirements.
- LLM integration rules.
- Prohibited architectural shortcuts.

Future agents must follow these conventions when adding new modules.

# 19. Implementation Phases

Work in the following phases.

## Phase 1: Project Foundation

- Initialize the project.
- Create pyproject.toml.
- Configure dependencies.
- Create directory structure.
- Implement application settings.
- Implement logging.
- Implement exception handling.
- Create main application entry point.

## Phase 2: Database Foundation

- Implement SQLAlchemy base.
- Implement database engine and session management.
- Configure SQLite.
- Configure MySQL/MariaDB.
- Configure PostgreSQL.
- Integrate Alembic.
- Create initial migration.

## Phase 3: Application Architecture

- Implement generic repository.
- Implement service conventions.
- Implement common schemas.
- Implement camelCase alias behavior.
- Implement pagination.
- Implement API router.

## Phase 4: Demonstration Module

- Implement Item model.
- Implement Item schemas.
- Implement Item repository.
- Implement Item service.
- Implement Item routes.
- Implement CRUD operations.

## Phase 5: Security and Health

- Implement password hashing utilities.
- Implement JWT utilities.
- Implement authentication and authorization dependency hooks.
- Implement health endpoint.
- Implement centralized error responses.

## Phase 6: LLM Foundation

- Implement provider interface.
- Implement shared request/response schemas.
- Implement provider adapter registration.
- Implement configuration.
- Ensure no provider is required for startup.

## Phase 7: Testing and Quality

- Implement all required tests.
- Run Ruff.
- Run type checking.
- Run Pytest.
- Verify Alembic migrations.
- Verify application startup.
- Resolve all failures.

## Phase 8: Documentation and Finalization

- Complete README.md.
- Complete AGENTS.md.
- Complete `.env.example`.
- Verify installation instructions.
- Verify native runtime.
- Provide implementation summary.

# 20. Mandatory Engineering Rules

Follow these rules throughout implementation:

1. Use direct SQLAlchemy 2.0 ORM, not SQLModel.
2. Use synchronous database sessions.
3. Use Alembic for schema migrations.
4. Keep routes thin.
5. Keep repositories focused on database operations.
6. Keep business logic in services.
7. Keep transaction commits in services or explicit application transaction boundaries, never repositories or route handlers.
8. Use Pydantic v2 schemas for API input/output.
9. Support camelCase API aliases.
10. Do not expose SQLAlchemy models directly.
11. Do not introduce microservices.
12. Do not introduce Redis or background workers in the initial foundation.
13. Do not require Docker.
14. Do not require an external LLM provider.
15. Do not hardcode credentials.
16. Do not automatically create or alter production database schemas at startup.
17. Do not implement placeholder functionality that appears complete but is not operational.
18. Do not silently skip tests or type checks.
19. Avoid unnecessary abstraction and overengineering.
20. Document any deviations from these requirements.

# 21. Acceptance Criteria

The project is considered complete only when:

- The application starts successfully using native Python.
- SQLite works without external services.
- MySQL/MariaDB and PostgreSQL connection configurations are implemented.
- Alembic is integrated and an initial migration exists.
- The Item CRUD module works end-to-end.
- Routes, services and repositories are properly separated.
- Transaction handling is consistent.
- camelCase request/response serialization works.
- Pagination works.
- Health endpoint works.
- Security utilities are implemented and tested.
- LLM provider abstraction exists without requiring a provider.
- Pytest passes.
- Ruff passes.
- Type checking passes, or any remaining limitations are explicitly documented.
- README and AGENTS.md are complete.
- No mandatory Docker, Redis or external infrastructure dependency exists.

# 22. Final Instructions to the Coding Agent

Before implementation:

1. Inspect the existing working directory.
2. If the directory contains an existing project, preserve existing work and inspect it before modifying anything.
3. Review the two reference repositories and their current documentation.
4. Present a short implementation plan.
5. Identify any requirement conflicts before making architectural decisions.

Then implement the project phase by phase.

Do not stop after generating the directory structure or writing placeholder files.

Run the application and execute the tests. Fix actual failures rather than merely reporting them.

Do not claim a feature is implemented unless it has working code and appropriate tests.

At completion, provide:

- Final directory structure.
- Implemented features.
- Dependency list.
- Installation commands.
- Database configuration instructions.
- Migration commands.
- Application startup command.
- Test and quality-check results.
- Any limitations or unverified database compatibility.
- Any deviations from this specification.

**Final objective:** Deliver a clean, reusable, production-oriented FastAPI foundation that can serve as the standard backend starting point for future Hexagon business applications.