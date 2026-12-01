# Framework FastAPI

Reusable controller and API model foundations for Python 3.13+.

This package owns the shared FastAPI (`fastapi==0.162.2`) and Pydantic
(`pydantic==2.14.3`) version pins. Applications retain unversioned direct
dependencies where they import these packages; FastAPI application extras,
such as `standard-no-fastapi-cloud-cli`, remain selected by the application.
After changing the Framework pins, refresh each consuming API's lockfile and
environment. Changing only this package's version number does not change the pins.

This package references framework_repository through an editable sibling path
to follow its shared SQLAlchemy version pin. Its own SQLAlchemy dependency is
unversioned; application Engine configuration remains in the application.

```python
from framework_fastapi.controllers.controller_base import ControllerBase
from framework_fastapi.models.model_base import ModelBase
```

- `controllers/controller_base.py`: extension point for lightweight HTTP controllers.
- `models/model_base.py`: API model base that obtains the Session factory from an
  application-owned `DatabaseSessionManager` shared by every model.

```text
framework_fastapi/
├── __init__.py
├── controllers/
│   ├── __init__.py
│   ├── controller_base.py
│   └── dependencies/
│       ├── __init__.py
│       └── dependency_api_retirement.py
└── models/
    ├── __init__.py
    └── model_base.py
```

Import classes and dependency factories directly from their defining modules;
package initializers do not re-export them.

## Application configuration

`ModelBase` receives a `DatabaseSessionManager`
(`framework_repository.database_session_manager`) and does not own an Engine.
Create one manager per database in the application's composition root (for
example `main.py`), build every model with it, and inject the models into
controllers or MCP tools. Controllers never receive the manager, Settings,
database URLs or Session factories. All models share one Engine and one
connection pool per process, so the pool limit does not grow with the number
of models.

The application's ModelBase forwards the manager to the Framework constructor.
Settings loading, environment paths, credentials, database dialects, pool sizes
and driver configuration remain in the application, typically in a
`config/database.py` function that builds the Engine from Settings.

`_create_session_factory()` returns the manager's shared factory. Pass it to a
new Service/UoW per operation. Do not share a Session across concurrent
requests.

Call the manager's `close()` once from application lifespan shutdown after
operations have finished. It disposes the Engine; repeated calls are safe and
later access initializes a new Engine. It does not close outstanding Sessions.
Models and controllers have no `close()` of their own.

## Endpoint retirement dependency

`controllers/dependencies/` contains reusable request dependencies. Each module
groups dependencies by purpose. `dependency_api_retirement.py` exposes
`create_api_retirement_dependency`, which creates a callable for FastAPI to invoke.

```python
from fastapi import APIRouter, Depends

from framework_common.enums.enum_language import EnumLanguage
from framework_fastapi.controllers.dependencies.dependency_api_retirement import (
    create_api_retirement_dependency,
)

_router: APIRouter = APIRouter(prefix="/api/v1/champion", tags=["Champion"])


def crawl() -> int:
    """Represent the endpoint handler that the dependency prevents from running."""
    return 0


_router.add_api_route(
    "/crawl",
    crawl,
    methods=["POST"],
    deprecated=True,
    dependencies=[
        Depends(
            create_api_retirement_dependency(
                str_replacement="/api/v3/champion/crawl",
                enm_language=EnumLanguage.KO_KR,
            )
        )
    ],
    responses={410: {"description": "This API endpoint has been retired."}},
)
```

The dependency raises HTTP 410 using Common's `EnumApiErrorCode.API_RETIRED`.
The default FastAPI response is `detail` containing `code`, a localized
`message`, and `replacement`. `enm_language` accepts Common's `EnumLanguage`:
`EN_US` (default), `ZH_TW`, or `KO_KR`. The example returns the Korean message
`이 API 엔드포인트는 더 이상 제공되지 않습니다.`. Language is fixed when creating
the dependency; it is not a request parameter and does not read request headers.
Omitted replacements serialize as null; no redirect occurs.
`deprecated=True` and the 410 response
description are separate OpenAPI declarations; the dependency does not set them.
Only the endpoint where the dependency is attached is rejected. No ILeague route
is retired automatically, and no token-validation dependency is implemented.

The package declares FastAPI directly. Request behavior is verified with an
isolated ASGI application; no consuming application's endpoints are modified.

## Package dependencies

This package directly depends on `framework_common` through the editable sibling
path `../framework_common`. Shared enums, including `EnumLanguage` and
`EnumApiErrorCode` with English, Traditional Chinese, and Korean messages, live in Common and are imported from
their defining modules under `framework_common.enums`; no FastAPI-specific Enum
copy or alias is retained.

The endpoint dependency uses FastAPI's `HTTPException` and HTTP status constants.
FastAPI is pinned to `fastapi==0.162.2` without CLI extras, and Pydantic is pinned
to `pydantic==2.14.3`; the package does not
require pydantic-settings or a database driver directly. SQLAlchemy is declared without a version
specifier and follows framework_repository's shared version pin.
Run `uv sync` in this package directory to create or synchronize its environment
using `uv.lock`.
