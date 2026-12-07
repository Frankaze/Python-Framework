# Framework Repository

Reusable SQLAlchemy repository and transaction foundations for Python 3.13+.

This package owns the shared SQLAlchemy version pin: `sqlalchemy==2.1.8` in
pyproject.toml. Consumers that import SQLAlchemy keep an unversioned direct
dependency and inherit this version through their Repository dependency chain.
After changing the pin, refresh each affected package's lockfile and environment.

- `models/entity_base.py`: shared entity mixin; each application owns its ORM registry.
- `models/standard_entity_base.py`: the four audit columns and the ORM flush handler.
  `DefinitionEntityBase` uses application-chosen keys. `TransactionEntityBase`
  adds an integer identity and a soft-delete flag. `IdentityEntityBase` adds
  the soft-delete flag and leaves the UUID column name to the application.
- `audit_context.py`: request-scoped and session-scoped actor UUIDs.
- `repositories/repository_base.py`: generic entity access and dynamic queries using an
  externally owned Session; it does not commit, roll back, or close the Session.
- `repositories/standard_repository_base.py`: common parent of the three typed repositories.
- `repositories/definition_repository_base.py`: `DefinitionRepositoryBase`, extending common
  operations for configuration/master data with application-owned business keys.
- `repositories/transaction_repository_base.py`: `TransactionRepositoryBase`, adding
  `get_by_id(int_id, *, lst_ormo_options=None)` for integer transaction keys.
- `repositories/identity_repository_base.py`: `IdentityRepositoryBase`, adding
  `get_by_uuid(uuid_key, *, lst_ormo_options=None)` for identity data keyed by a
  random UUID, such as users. The key column is named per table (`user_uuid`).
- `database_session_manager.py`: `DatabaseSessionManager`, the process-wide owner of
  one application-built Engine and its Session factory, created lazily under a lock.
  Every API model shares it; `close()` disposes the Engine once at shutdown.
- `unit_of_work.py`: lazy Session creation and explicit root/child transaction
  ownership. Children share the root Session and rollback-only state. Leaving
  the root context rolls back uncommitted changes and closes it, without an
  automatic commit. Children are not SQL SAVEPOINTs.

## Structure and imports

```text
framework_repository/
├── __init__.py
├── audit_context.py
├── database_session_manager.py
├── unit_of_work.py
├── models/
│   ├── __init__.py
│   ├── definition_entity_base.py
│   ├── entity_base.py
│   ├── identity_entity_base.py
│   ├── standard_entity_base.py
│   └── transaction_entity_base.py
└── repositories/
    ├── __init__.py
    ├── repository_base.py
    ├── definition_repository_base.py
    ├── identity_repository_base.py
    ├── standard_repository_base.py
    └── transaction_repository_base.py
```

```python
from framework_repository.database_session_manager import DatabaseSessionManager
from framework_repository.unit_of_work import UnitOfWork
from framework_repository.models.entity_base import EntityBase
from framework_repository.repositories.repository_base import RepositoryBase
from framework_repository.repositories.definition_repository_base import (
    DefinitionRepositoryBase,
)
from framework_repository.repositories.identity_repository_base import (
    IdentityRepositoryBase,
)
from framework_repository.repositories.transaction_repository_base import (
    TransactionRepositoryBase,
)
```

Class modules follow the same role folders as consuming applications. UnitOfWork
remains package-level transaction infrastructure. Import each class from its
defining module; package initializers do not re-export classes.

## Persistence errors

UoW lifecycle checks use `PersistenceError` from
`framework_common.errors.containers.persistence_error`. Re-entering an active context raises
`AlreadyActiveError`; accessing a closed context raises `ClosedError`, whose
`method` identifies the requested operation. A rollback-only transaction rejects
commit/flush with `TransactionMarkedForRollbackError`, also carrying `method`.
A child `rollback()` first marks the shared transaction rollback-only, then
raises `TransactionRollbackRequestedError`. Propagation out of the root context
causes the actual rollback; catching the request does not clear the shared flag.
Root rollback executes immediately and clears it. These errors contain no
response messages and do not inherit function-validation errors. Original
database exceptions continue to propagate unchanged.

## Application entity base

Create one declarative base per application, combining the Framework mixin with
SQLAlchemy's `DeclarativeBase`. Concrete table entities inherit this application
base. Each application gets a separate registry and metadata.

```python
from sqlalchemy.orm import DeclarativeBase

from framework_repository.models.entity_base import EntityBase as FrameworkEntityBase


class EntityBase(FrameworkEntityBase, DeclarativeBase):
    """Application-owned declarative base for mapped entities."""
```

Use the application base directly for custom mappings. For standard mappings,
combine the application base with the appropriate Framework entity class.
The application can set `audit_user_fk_target` and `default_audit_user_uuid`
on its abstract standard base. Runtime writes resolve the actor from the
Session, the operation scope, or the application default. An audited write
requires an actor UUID. ORM updates retain the creator and any explicitly
assigned update timestamp. SQL scripts specify their own audit fields.

## Repository hierarchy

```text
RepositoryBase[TEntity]
└── StandardRepositoryBase[TEntity]
    ├── DefinitionRepositoryBase[TEntity]
    ├── IdentityRepositoryBase[TEntity]
    └── TransactionRepositoryBase[TEntity]
```

The common base provides `get_many`, `get_first`, `add`, and `delete`. The
transaction subclass provides `get_by_id` and the identity subclass provides
`get_by_uuid`; missing keys return `None`. Loader
options refresh cached entities through `populate_existing` as before.

Definition repositories implement business-key methods such as `get_by_name`
or `get_by_version` using the common query operations. Each application may
subclass the appropriate Framework base for its own shared behavior. Existing
consumers of `RepositoryBase.get_by_id` must switch to
`TransactionRepositoryBase`; there is no compatibility alias on the common base.
`RepositoryBase` is also available directly for custom repositories.

The three bases follow the data categories: definition data uses business keys,
transaction data uses an integer identity `id` because its rows have a meaningful
order, and identity data uses a random UUID because it has no meaningful order
and its key may appear in URLs or tokens. `delete()` is the common hard delete;
transaction and identity repositories that soft-delete override it themselves.

## Operation-aware updates

`apply_update(ent_entity, dic_values, dic_enm_operations=None)` stages changes to
a tracked ORM entity and returns whether a write was staged. Operand dictionary
keys and operation dictionary keys are ORM attribute names. Omitted operations
default to `EnumUpdateOperation.ASSIGN`; no Domain Model or raw tuple is accepted.

- Assign replaces a value and skips equal values.
- Increment stages `column = column + operand` for numeric columns.
- Append stages SQL string concatenation for text columns.

All operation operands are checked before mutating the entity. Existing pending
assignments or SQL expressions are preserved when composing another operation.
SQL expressions reference database values rather than stale Python calculations.
Before flush, an operated ORM attribute may hold a SQL expression; SQLAlchemy
expires that attribute after flush and reads its result on subsequent access.

NULL propagates; the method does not treat it as zero or empty text. Increment
by zero and Append of empty text skip writes. Other relative operations count as
staged writes, including operations on NULL. Application mappers validate schema
capacity; the database enforces constraints on the resulting stored values.
ORM flush applies the audit rules for standard entities. No explicit flush or
commit is performed by this operation.

Repositories share the UoW-owned Session and never submit transactions themselves.
`UnitOfWork.create_sub_unit()` returns a Framework `UnitOfWork` with the same
transaction ownership rules.

## Dependencies

The implementation requires SQLAlchemy. The shared database is PostgreSQL, so
this package also pins the psycopg driver (`psycopg[binary]==3.3.9`); the
Repository code itself does not import psycopg. The application still creates
its own Engine with the `postgresql+psycopg` dialect and its Session factory.
SQLAlchemy is pinned to `sqlalchemy==2.1.8`. Run `uv sync` in this package
directory to create or synchronize its environment using `uv.lock`.
