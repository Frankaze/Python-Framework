# Framework Service

English · [繁體中文](../docs/i18n/readme/framework_service/README.zh-TW.md)

Shared service lifecycle, assignment tracking, query mapping, and partial updates
for Python 3.13+.

```python
from framework_service.models.dm_assigned_base import DmAssignedBase
from framework_service.models.dm_update_base import DmUpdateBase
from framework_service.services.application.service_base import ServiceBase
from framework_service.services.application.service_crawl_base import ServiceCrawlBase
```

```text
framework_service/
├── __init__.py
├── models/
│   ├── __init__.py
│   ├── dm_assigned_base.py
│   └── dm_update_base.py
└── services/
    ├── __init__.py
    └── application/
        ├── __init__.py
        ├── service_base.py
        └── service_crawl_base.py
```

Class modules follow the same role folders as consuming applications. Mapper
bases remain nested in `ServiceBase`. Import each class from its defining module;
package initializers do not re-export classes.

`ServiceBase` accepts exactly one of a Session factory or an existing Framework
`UnitOfWork`. It creates a root UoW for a factory, or uses the supplied UoW as-is,
and delegates context entry and exit to it. Commits remain explicit. Compose
services by supplying child UoWs when their operations must share a transaction.

## Assigned Query and Update models

`DmAssignedBase` tracks explicit assignments in an internal set and exposes an
immutable `assigned_fields` snapshot. Model constructors initialize backing fields
directly; property setters assign values and register their property names.
Default `None` values are unassigned. Explicitly setting a field to `None` marks
it assigned, just as assigning `False`, zero, or any other value does.

Applications subclass this base for Query fields and `DmUpdateBase` for
operation-aware Update fields.
Read and Create models need not inherit it. Updates are independent models;
they do not inherit Create fields or assume the same allowed attributes.
The protected `_assign_fields()` helper routes supplied constructor keywords
through setters using an application-defined argument-to-property map. Omitted
keywords stay unassigned; explicitly supplied `None` is assigned. Unknown
arguments raise `ValueValidationNotAllowedError` before setters are called.

## Query and update mapping

`ServiceBase.MapperBase[TQuery]` defines the abstract class method `to_conditions()`
contract, with `TQuery` bounded by `DmAssignedBase`. `_get_query_conditions()`
rejects a missing or unassigned query and empty mapped conditions, without
creating a Session or running SQL. Application mappers map assigned `None` to
`IS NULL`; omitted fields generate no predicate.

`ServiceBase.UpdateMapperBase[TUpdate]` defines the abstract class method
`to_update_values()` contract. Application mappers validate every assigned value
and return a dictionary of ORM attribute names and converted values. Explicit
`None` means SQL NULL and must be rejected for non-nullable fields as appropriate.
This supports property/column renaming and application-specific Enum conversion.

`_get_update_values()` rejects a missing/unassigned update and empty mappings.
`_apply_update(entity, update, mapper)` validates all mapped values and returns
whether changes were staged. For `DmUpdateBase`, it delegates to
`RepositoryBase.apply_update()` using the UoW Session. Legacy `DmAssignedBase`
updates retain assignment-only behavior. It does not attach detached objects,
mutate audit timestamps, or flush/commit.
Applications use tracked Session entities, enforce business rules, update their
own audit fields only when changed, and retain their transaction boundaries.

## Update operations

An Update model setter calls `_parse_update_value(prop_field, obj_value)` and
stores the returned operand in its backing field. Plain values default to
`EnumUpdateOperation.ASSIGN`; `(value, operation)` explicitly selects an operation.
The setter declares allowed operations: assignment for every supported field,
increment for numeric fields, and append for text fields. Enum, boolean, and date
fields use assignment only. Concrete setters declare the value and tuple types
directly, without Arguments or TypedDict helpers. Query/Read/Create stay unchanged.

```python
from framework_common.enums.enum_update_operation import EnumUpdateOperation

# An application-defined Update model with operation-aware setters.
_dm_update.instrument_name = "TSMC"
_dm_update.volume = (100, EnumUpdateOperation.INCREMENT)
_dm_update.instrument_name = ("(test)", EnumUpdateOperation.APPEND)
```

Getters return operands, not tuples or calculated database results.
`update_operations` exposes an immutable snapshot; a later plain assignment
resets that field to Assign. The last assignment to a model field wins; setting
two Increment tuples does not accumulate two requests in the model.
Malformed tuples, unsupported operations, and None operands for Increment or
Append are rejected before registration. Mappers still validate operand types,
nullability, precision, and schema limits. Database constraints apply to results.

`UpdateMapperBase.to_update_operations()` defaults to matching model/ORM names.
Override it along with `to_update_values()` when names differ. Repository receives
converted operands and operation mappings, never the Domain Model or raw tuples.
The Repository stages SQL arithmetic/concatenation; the outer UoW executes it at
flush. NULL propagates, without COALESCE. Zero increments and empty appends are
no-ops; other relative operations count as staged writes even when SQL produces
NULL. Services may consequently update audit timestamps for these writes.

The implementation declares unversioned `sqlalchemy` directly, follows the
version pin in framework_repository, and imports `UnitOfWork`
from `framework_repository`, referenced through the editable relative path
`../framework_repository`. Keep both packages as sibling directories and run
`uv sync` in this package directory to create or synchronize its environment
using `uv.lock`.

Mapper base methods retain `@abstractmethod` and use `@classmethod` so their
fallback can identify the calling subclass. An inherited or explicitly invoked
base implementation raises `FunctionValidationNotImplementedError`, carrying
`owner_type=cls` and the base function object in `method`. Existing concrete
static-method overrides remain supported. Python's ABC instantiation checks
remain in effect; these errors do not replace interpreter-generated TypeError.

`DmAssignedBase._assign_fields()` rejects unknown constructor argument names with
`ValueValidationNotAllowedError` before invoking any setters. The field is the
`dic_values` Parameter, the actual value is the alphabetically first unknown
name, and allowed values contain the sorted supported argument names. This
validates names without retaining supplied values or formatting a message.

## Crawl Ownership

`ServiceCrawlBase` extends `ServiceBase` for services that perform crawls.
`ServiceCrawlBase._crawl_scope(scope)` is a context manager owning a nonblocking
OS file lock. Lock acquisition and release are implemented within this base;
there is no separate public `CrawlGuard`. General services inherit `ServiceBase`,
which has no crawl-specific methods. Use the
same application scope across services that must not crawl concurrently. Hold
it through source access, persistence, commit and failure rollback. Contention
raises `framework_common.errors.standalones.crawl.crawl_already_running_error.CrawlAlreadyRunningError`; the HTTP layer decides
the response status. This adds no implicit transaction or commit behavior.

Windows uses `msvcrt.locking`, Unix uses `fcntl.flock`. Workers must share the
host temp directory and scope. Locks release on close or process termination;
persistent lock files must not be removed while workers may use them. Separate
hosts or isolated container temp directories require distributed coordination.


Pass `fnc_running_error` to `_crawl_scope` to select an application error factory,
for example `PatchError.CrawlAlreadyRunningError`. The scope instantiates it only on
contention. This preserves Framework independence from application classes.
