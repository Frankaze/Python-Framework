# Framework Job

English · [繁體中文](../docs/i18n/readme/framework_job/README.zh-TW.md)

Reusable job package maintained by Frankaze. Requires Python 3.13 or later.

It provides job base classes, a cron scheduler with manual runs, and the
contracts an application implements to supply job definitions, API credentials
and execution records. It has no database, ORM or web dependency. HTTP calls use
the standard library.

This package owns the shared `APScheduler ==3.11.3` version pin and depends on
`framework_common` and `framework_utility` through editable relative paths.

## Structure

```text
framework_job/
├── job_scheduler.py                          JobScheduler
├── jobs/
│   ├── job_base.py                           JobBase
│   ├── job_api_base.py                       JobApiBase
│   └── job_service_base.py                   JobServiceBase
├── protocols/
│   ├── provider_api_auth_protocol.py         ProviderApiAuthProtocol
│   ├── provider_job_definition_protocol.py   ProviderJobDefinitionProtocol
│   └── recorder_job_execution_protocol.py    RecorderJobExecutionProtocol
└── viewmodels/
    ├── vmjb_definition.py                    VmjbDefinition
    └── vmjb_execution.py                     VmjbExecutionContext, VmjbExecutionResult
```

Package initializers are empty; import each class from its defining module.

## Development

Run commands from this package directory:

```powershell
uv sync --locked
```

This package has its own virtual environment and lockfile. It is not part of a
uv workspace and does not depend on any consuming application's packages.

Consumers depend on framework_job through an editable relative path and inherit
the APScheduler version. Change this package's pin to upgrade APScheduler, then
refresh the affected consumers' lockfiles and environments. Consumers that
import APScheduler directly declare it without their own version specifier.

## Usage

```python
from framework_job.job_scheduler import JobScheduler
from framework_job.jobs.job_api_base import JobApiBase
from framework_job.jobs.job_service_base import JobServiceBase


class JobSyncPrice(JobServiceBase[int]):
    """Sync prices; zero changed rows is still a success."""

    def _execute_service(self, vmjb_context: VmjbExecutionContext) -> int:
        with self._fnc_create_service() as _srv_price:
            return _srv_price.sync_price()

    def _evaluate_result(
        self, vmjb_context: VmjbExecutionContext, result: int, str_response: str | None
    ) -> VmjbExecutionResult:
        return VmjbExecutionResult(
            status=EnumJobExecutionStatus.SUCCEEDED,
            response=str_response,
            result_summary=f"{result} rows changed",
        )


scheduler: JobScheduler = JobScheduler(
    provider_job_definition, recorder_job_execution, provider_api_auth
)
scheduler.register("sync-price", JobSyncPrice(fnc_create_service))
scheduler.register("crawl-stock", JobApiBase(flt_timeout=60.0))

scheduler.run_now("sync-price")  # CLI: one manual run, no background threads

scheduler.start()  # Service: returns immediately
try:
    event_stop.wait()  # The entry point keeps the process alive.
finally:
    scheduler.shutdown()
```

The example omits the ViewModel and enum imports and the job's constructor.
Importing the package or constructing `JobScheduler` starts nothing. Only
`start()` creates threads.

## Application contracts

| Protocol | The application provides |
| --- | --- |
| `ProviderJobDefinitionProtocol` | `list_enabled_jobs()`, read at each `start()`, and `get_job()`, read at each `run_now()` |
| `RecorderJobExecutionProtocol` | `start()` commits a Running record and returns its ID; `finish()` commits the outcome; `interrupt_stale()` marks leftover Running records. Each call uses its own transaction and may come from several threads |
| `ProviderApiAuthProtocol` | `get_headers()`, called for every API execution; optional when no API needs credentials |

Every datetime passed out is UTC-aware. Convert it with
`function_datetime.to_utc_naive` before writing a `TIMESTAMP` column.

`interrupt_stale()` cannot tell a leftover record from a `run_now()` still active
in another process. The implementation decides which records are stale. Run one
scheduler per set of jobs; there is no lock across processes.

## Registration rules

Every enabled job must be registered, including API jobs without custom behavior
(`JobApiBase` can be registered directly). `start()` raises `ValueError` before
touching records or scheduling anything when an enabled job:

- is not registered, or its key is defined twice;
- has type `API` without a `JobApiBase`, or `SERVICE` without a `JobServiceBase`;
- has type `API` without an absolute http(s) `api_url`;
- has an invalid cron expression or time zone.

A job with `cron_expression=None` is not scheduled and only runs manually.
Definition changes take effect at the next `start()`.

## Cron rules

- Exactly five fields, interpreted in the IANA `time_zone`.
- Weekdays are `*` or English names, ranges and lists: `mon-fri`, `sat,sun`.
  Numbers are rejected because APScheduler 3 counts 0 as Monday while cron counts
  it as Sunday. Steps such as `*/2` and ranges that wrap, such as `sun-mon`, are
  also rejected.
- When both day of month and weekday are restricted, APScheduler requires both to
  match. Traditional cron requires either one.

Scheduled jobs use `max_instances=1`, `coalesce=True` and a misfire grace of 300
seconds (`int_misfire_grace_seconds`). `run_now()` is outside `max_instances`, so
it can overlap a scheduled run. It also accepts a disabled job.

## Execution and recording

Scheduled and manual runs share one flow: `recorder.start()`, run the job, then
`recorder.finish()`. `schedule_at` is the planned time of a scheduled run and
`None` for a manual one.

- An exception becomes `Failed` with an empty response and a summary of its type
  and message. The traceback is logged with `execution_id`.
- Summaries are limited to 1000 characters.
- `mask_sensitive_text()` on the job is applied to every response and summary
  before recording. The default keeps the text, so override it when a job handles
  secrets. Tracebacks in the log are not masked.
- A job must return a final status; `Pending` or `Running` is recorded as `Failed`.
- If `finish()` itself fails, the error is logged as critical and raised.

One job instance serves all executions, so do not keep per-execution state in its
fields.

### JobApiBase

Sends a POST without a body by default. The response body is kept for every
status, including 4xx and 5xx, up to 1 MiB. A timeout or a lost connection fails
with a summary stating that the remote execution result is unconfirmed. This
includes a 2xx body shorter than its `Content-Length`. An error status keeps its
`HTTP <status>` summary, but an incomplete error body is dropped. Redirects are
not followed, so credentials never reach another host; they count as failures.

| Override | Default |
| --- | --- |
| `http_method` | `POST` |
| `_build_query_params(vmjb_context)` | None; values are added to the query in `api_url` |
| `_build_body(vmjb_context)` | None; a dictionary is sent as JSON |
| `_evaluate_response(vmjb_context, int_status_code, str_response)` | 2xx succeeds. Override it when a status such as 202 does not prove completion |

### JobServiceBase

Subclasses implement `_execute_service()` and `_evaluate_result()`. The result is
stored as JSON text; `None` stays empty while `False` and `0` are kept. Dates,
`Decimal`, `UUID` and `Enum` are supported. Convert other objects to the fields
that may be stored. A result that cannot be serialized is logged and left out
without changing the job's status.

## Tests

`framework_test/src/framework_test/unit/job/` covers this package offline, using
the in-memory fakes in `framework_test/support/fakes/job/`.

Official APScheduler documentation: <https://apscheduler.readthedocs.io/en/3.x/>.
