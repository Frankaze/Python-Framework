# Framework FastAPI

[English](../../../../framework_fastapi/README.md) · 繁體中文

供 Python 3.13 以上使用的 Controller 與 API Model 基底。此套件鎖定 `fastapi==0.162.2` 和 `pydantic==2.14.3`，應用程式保留不指定版本的直接依賴並選擇需要的 FastAPI extras。變更鎖定版本後同步各 API 的環境與鎖定檔。SQLAlchemy 透過同層可編輯的 Repository 依賴沿用共用版本，Engine 設定由應用程式管理。

```python
from framework_fastapi.controllers.controller_base import ControllerBase
from framework_fastapi.models.model_base import ModelBase
```

- `ControllerBase` 保存 access guard，對輕量 HTTP controller 提供 `_require_access()`。
- `dependency_access_level.py` 提供 `Caller` 與 `AccessLevelGuard`。
- `ModelBase` 從應用程式共用的 `DatabaseSessionManager` 取得 Session factory。

```text
framework_fastapi/
├── __init__.py
├── controllers/
│   ├── __init__.py
│   ├── controller_base.py
│   └── dependencies/
│       ├── __init__.py
│       ├── dependency_access_level.py
│       └── dependency_api_retirement.py
└── models/
    ├── __init__.py
    └── model_base.py
```

類別和依賴 factory 直接從定義模組匯入。

## 應用程式組態

應用程式在組裝入口（如 `main.py`）為每個資料庫建立一個 `DatabaseSessionManager`。建構各 Model 時傳入 manager，再把 Model 注入 Controller 或 MCP tool。Controller 透過 Model 存取功能，設定、資料庫 URL 與 Session factory 留在應用程式組裝範圍。各 Model 共用 Engine 與連線池。

應用程式的 ModelBase 將 manager 轉給 Framework 基底。資料庫方言、憑證、環境檔、連線池大小與驅動由應用程式設定，通常由 `config/database.py` 根據 Settings 建立 Engine。`_create_session_factory()` 回傳共用 factory，每次操作建立新的 Service／UoW，並行請求應各用自己的 Session。

在應用程式關閉且操作結束後，於 lifespan 呼叫 manager 的 `close()`。它釋放 Engine，重複呼叫安全，再次使用會重建 Engine。未關閉的 Session 由其擁有者處理。

## 端點退役依賴

`dependency_api_retirement.py` 提供 `create_api_retirement_dependency`，供 FastAPI 呼叫。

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

此依賴透過 Common 的 `EnumApiErrorCode.API_RETIRED` 回應 HTTP 410，預設 `detail` 含 `code`、在地化的 `message` 與 `replacement`。語言在建立依賴時指定，可用 `EN_US`（預設）、`ZH_TW`、`KO_KR`。範例回傳韓文。未提供替代端點時為 null，請求不會重新導向。

`deprecated=True` 與 410 說明由路由在 OpenAPI 個別宣告。只有加入依賴的路由會退役。此功能在獨立 ASGI 應用程式驗證，消費端可各自選擇套用。

## 存取層級依賴

每條路由可宣告最低層級，順序是 `GUEST`、`STANDARD`、`ADMIN`。

- `Caller` 保存 `access_level` 與 `user_uuid`。訪客 UUID 為 `None`，可用 `Caller.guest()` 建立，類別本身不依賴 FastAPI。
- `AccessLevelGuard(fnc_resolve_caller, enm_language=EN_US)` 將 Bearer 憑證交由應用程式 resolver 建立 `Caller`。`require(level)` 回傳供 route、router 或 `Annotated` 使用的 `Depends`。`audit_routes(app_api, set_str_excluded_paths)` 在啟動時找出缺少本 guard 宣告的 API 路由並拋出例外。
- `ControllerBase(grd_access=None)` 保存 guard。`_require_access(level)` 回傳其依賴，缺少 guard 時拋出 `RuntimeError`。目前 guard 可省略，方便消費端接入。

訪客層級不足回傳 HTTP 401 `SIGN_IN_REQUIRED`，含 `WWW-Authenticate: Bearer`。已登入者層級不足回傳 HTTP 403 `ACCESS_LEVEL_INSUFFICIENT`。`detail` 含 `code` 與在地化 `message`。Resolver 也可以在憑證無效時直接回傳 HTTP 401 `TOKEN_INVALID`。

高於訪客的層級來自通過驗證的帳號。人員登入，腳本、工作與內部網站使用服務帳號 token，讓請求可追溯。代理伺服器或容器可能讓來源位址看起來都在本機，因此應用程式應依帳號判斷層級。尚無登入時 resolver 回傳訪客，受保護路由會應答 401。

受保護路由透過 `HTTPBearer` 取得憑證，OpenAPI 宣告 Bearer scheme，Swagger UI 顯示授權按鈕及鎖頭。訪客路由直接讀取同個 header，Swagger UI 不會對訪客路由送出它保存的憑證。

```python
from typing import Annotated

from framework_common.enums.enum_access_level import EnumAccessLevel
from framework_fastapi.controllers.dependencies.dependency_access_level import (
    AccessLevelGuard,
    Caller,
)


def resolve_caller(str_credential: str | None) -> Caller:
    """Application resolver: look up the token or API key and load the user's level."""
    ...


# Composition root: one guard per application.
grd_access: AccessLevelGuard = AccessLevelGuard(resolve_caller)


class ClrChampion(ControllerBase):
    def __init__(self, mod_champion: ModChampion, grd_access: AccessLevelGuard) -> None:
        super().__init__(grd_access)
        self._router: APIRouter = APIRouter(prefix="/champion", tags=["Champion"])
        self._router.add_api_route(
            "/crawl",
            self.crawl,
            methods=["POST"],
            dependencies=[self._require_access(EnumAccessLevel.ADMIN)],
        )

    # A handler that needs the caller receives it as a parameter instead:
    # caller: Annotated[Caller, grd_access.require(EnumAccessLevel.STANDARD)]


app.include_router(clr_champion.router, prefix="/api")
grd_access.audit_routes(app_api=app)  # after the last include_router
```

公開路由明確宣告 `GUEST`。同層級使用同一 callable，router 和 route 同時宣告該層級時，每個請求只解析一次。傳給 API model 的是 `caller.user_uuid`。掛載的子應用程式不在 FastAPI API 路由稽核中，MCP tool 採 MCP SDK 的驗證。

## 套件依賴

以可編輯路徑 `../framework_common` 直接依賴 Common。`EnumLanguage`、`EnumApiErrorCode` 與中英韓訊息都從 Common 定義模組匯入。端點依賴使用 FastAPI 的 `HTTPException` 和狀態常數。此套件的 FastAPI 不含 CLI extras，Pydantic 不需要 pydantic-settings，資料庫驅動由應用程式提供。在套件目錄執行 `uv sync`，以 `uv.lock` 同步環境。
