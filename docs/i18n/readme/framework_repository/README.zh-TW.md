# Framework Repository

[English](../../../../framework_repository/README.md) · 繁體中文

供 Python 3.13 以上使用的 SQLAlchemy Repository 與交易基礎。此套件在 `pyproject.toml` 鎖定 `sqlalchemy==2.1.8`。直接匯入 SQLAlchemy 的消費端宣告不指定版本的直接依賴，透過 Repository 依賴鏈取得版本。改版後同步各受影響套件的鎖定檔及環境。

- `EntityBase` 是共用實體 mixin，ORM registry 由應用程式管理。`EntityStandardBase` 提供四個稽核欄位與 ORM flush handler。定義資料採自訂鍵，交易資料使用整數識別欄位與軟刪除旗標，身分資料使用軟刪除旗標並由應用程式命名 UUID 欄位。
- `audit_context.py` 保存請求和 Session 範圍的操作者 UUID。
- `RepositoryBase` 以外部 Session 提供一般存取與動態查詢。三種具型別的 Repository 共用 `RepositoryStandardBase`。
- `DatabaseSessionManager` 以鎖延後建立應用程式提供的 Engine 與 Session factory。所有 API model 共用這個 manager，關閉時呼叫一次 `close()`。
- `repository_cache.py` 提供選用的 `@cached` 與 Redis cache-aside 操作，`cache_transaction.py` 收集 ORM 寫入影響的快取範圍。
- `UnitOfWork` 延後建立 Session，根 UoW 擁有交易。子 UoW 共用根 Session 與 rollback-only 狀態。根 context 離開時回滾尚未提交的變更並關閉 Session。子 UoW 共用同一交易。

## 結構與匯入

```text
framework_repository/
├── __init__.py
├── audit_context.py
├── cache_transaction.py
├── database_session_manager.py
├── repository_cache.py
├── unit_of_work.py
├── models/
│   ├── __init__.py
│   ├── entity_base.py
│   ├── entity_definition_base.py
│   ├── entity_identity_base.py
│   ├── entity_standard_base.py
│   └── entity_transaction_base.py
└── repositories/
    ├── __init__.py
    ├── repository_base.py
    ├── repository_definition_base.py
    ├── repository_identity_base.py
    ├── repository_standard_base.py
    └── repository_transaction_base.py
```

```python
from framework_repository.database_session_manager import DatabaseSessionManager
from framework_repository.unit_of_work import UnitOfWork
from framework_repository.models.entity_base import EntityBase
from framework_repository.repositories.repository_base import RepositoryBase
from framework_repository.repositories.repository_definition_base import (
    RepositoryDefinitionBase,
)
from framework_repository.repositories.repository_identity_base import (
    RepositoryIdentityBase,
)
from framework_repository.repositories.repository_transaction_base import (
    RepositoryTransactionBase,
)
```

類別放在與應用程式相同用途的目錄。`UnitOfWork` 位於套件根目錄，匯入時請指定定義模組。

## 持久化錯誤

UoW 使用 Common 的 `PersistenceError`。重進作用中 context 會拋出 `AlreadyActiveError`，操作已關閉的 context 會拋出帶有 `method` 的 `ClosedError`。交易標記 rollback-only 時，commit 和 flush 會拋出帶 `method` 的 `TransactionMarkedForRollbackError`。

子 UoW 呼叫 `rollback()` 會標記共享交易，並拋出 `TransactionRollbackRequestedError`。錯誤傳出根 context 時實際回滾。攔截例外仍保留標記，根 UoW 回滾才執行回滾並清除標記。這些類別提供交易狀態，原始資料庫例外照常向外傳遞。

## 應用程式實體基底

每個應用程式結合 Framework mixin 與 SQLAlchemy `DeclarativeBase`，建立自己的 registry 與 metadata。實體繼承應用程式的基底。

```python
from sqlalchemy.orm import DeclarativeBase

from framework_repository.models.entity_base import EntityBase as FrameworkEntityBase


class EntityBase(FrameworkEntityBase, DeclarativeBase):
    """Application-owned declarative base for mapped entities."""
```

自訂 mapping 可直接使用此基底。標準 mapping 再搭配適合的 Framework 實體類別。應用程式可在抽象標準基底設定 `audit_user_fk_target` 與 `default_audit_user_uuid`。寫入時依 Session、操作範圍或應用程式預設取得操作者 UUID。ORM 更新保留建立者和外部明確設定的更新時間，SQL 腳本自行填寫稽核欄位。

## Repository 階層

```text
RepositoryBase[TEntity]
└── RepositoryStandardBase[TEntity]
    ├── RepositoryDefinitionBase[TEntity]
    ├── RepositoryIdentityBase[TEntity]
    └── RepositoryTransactionBase[TEntity]
```

共用基底提供 `get_many`、`get_first`、`add` 與硬刪除 `delete`。交易基底加上 `get_by_id(int_id, *, lst_ormo_options=None)`，身分基底加上 `get_by_uuid(uuid_key, *, lst_ormo_options=None)`。查無資料回傳 `None`。Loader options 透過 `populate_existing` 更新已載入的實體。

定義資料依業務鍵實作 `get_by_name` 等查詢。交易資料用有順序意義的整數 `id`，身分資料用隨機 UUID，欄位依資料表命名，例如 `user_uuid`。需要軟刪除的 Repository 自行覆寫 `delete()`。原本從共用基底使用 `get_by_id` 的呼叫端改用交易基底。自訂 Repository 可以直接使用 `RepositoryBase`。

## 支援運算的更新

`apply_update(ent_entity, dic_values, dic_enm_operations=None)` 修改 Session 追蹤的 ORM 實體，回傳是否已安排寫入。字典鍵使用 ORM 屬性名稱，省略運算時採 `EnumUpdateOperation.ASSIGN`。

- Assign 取代值，相同時跳過。
- Increment 為數值欄安排 SQL 加法。
- Append 為文字欄安排 SQL 串接。

所有 operand 先驗證才修改實體，新的運算會保留並接續已安排的值或 SQL 運算式。flush 前屬性可能是 SQL 運算式，flush 後會在下次存取讀取結果。NULL 依 SQL 傳播。加零或附加空字串跳過，其餘相對運算即使涉及 NULL 也算寫入。應用程式 mapper 驗證欄位容量，資料庫檢查結果，稽核在 ORM flush 執行。Repository 使用 UoW 的 Session，flush 和 commit 由外層控制。`create_sub_unit()` 回傳遵循同樣所有權規則的 Framework UoW。

## Repository 讀取快取

建立 `DatabaseSessionManager` 時可注入共享的 `RepositoryCache`。提供支援 `eval()` 的同步 Redis client、專案名稱與 ORM 實體受影響的資源對照。對照應涵蓋 join 或其他間接依賴，名稱用小寫且避開 key 分隔字元。

```python
from sqlalchemy import select
from sqlalchemy.orm import Session

from framework_repository.database_session_manager import DatabaseSessionManager
from framework_repository.repositories.repository_base import RepositoryBase
from framework_repository.repository_cache import RepositoryCache, cached

# The application supplies the client, Engine factory, and mapped classes.
cache = RepositoryCache(
    redis_client, "example", {TbSeason: ("season", "patch"), TbPatch: ("patch",)}
)
dsm_session = DatabaseSessionManager(create_db_engine, cache=cache)


class RepoPatch(RepositoryBase[TbPatch]):
    def __init__(self, sqls: Session) -> None:
        super().__init__(sqls, TbPatch)

    @cached("patch", int_ttl_seconds=120)
    def list_patch_versions(self, str_season_name: str) -> list[str]:
        _stmt = (
            select(TbPatch.patch_version)
            .where(TbPatch.season_name == str_season_name)
            .order_by(TbPatch.sequence_no, TbPatch.patch_version)
        )
        return list(self._sqls.scalars(_stmt))
```

`@cached` 適用於回傳 JSON 值的唯讀方法。先把 ORM 實體投影成一般值，將所有影響結果的輸入放在方法簽名。快取鍵支援字串、整數、布林與 `None`。帶鎖查詢、`bol_for_update=True`、未設定快取、非正 TTL、無法表示的參數、在 UoW 外執行或已有交易的 Session 都直接查資料庫。

等效的參數順序和預設值產生同一 key，例如 `ileague:patch:list_patch_versions:str_season_name=2026:int_min_sequence=10`。資源版本存在 `ileague:patch` 及查詢值中，Redis script 一次比對版本並設定 TTL。失效前啟動的查詢可回傳自己的資料庫結果，舊結果無法填入新版本。舊資料按 TTL 過期，兩個 key 須位於相同伺服器或 slot，採 Redis Cluster 前須決定分片 key 配置。

根 UoW 在資料庫成功 commit 後更新資源版本。插入、ORM 追蹤欄位的變更和刪除（含 ORM cascade）會自動收集。大量 SQL、未映射的關聯表寫入或資料庫端觸發的變更，以 `uow.mark_cache_changed("patch", ...)` 在同一交易明確標記。在 UoW 外執行 seed、migration 或手動 SQL 時，實際 commit 後呼叫 `cache.invalidate("patch", ...)`。UoW 使用擁有資料庫 commit 的 Session。

資料庫 commit 和 Redis 失效之間存在時間差。讀取或填入失敗時仍可用資料庫，失效失敗會依資源寫入日誌，舊值的存續時間受 TTL 限制。Redis client 由應用程式提供。

## 依賴

此套件依賴 SQLAlchemy，並為 PostgreSQL 鎖定 `psycopg[binary]==3.3.9`。應用程式以 `postgresql+psycopg` 建立 Engine 與 Session factory。在套件目錄執行 `uv sync`，以 `uv.lock` 同步環境。
