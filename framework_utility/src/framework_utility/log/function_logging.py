"""Configure stdout logging shared by application entry points."""

import logging
import sys
from time import gmtime
from typing import TextIO

from framework_common.enums.enum_log_level import EnumLogLevel

# Framework loggers always follow the application's level.
FRAMEWORK_LOGGER_PREFIX: str = "framework_"


def configure(
    enm_log_level: EnumLogLevel,
    *,
    tpl_str_logger_prefixes: tuple[str, ...],
) -> None:
    """Send logs to stdout in UTC so Docker can collect them.

    The level applies to the application's own packages and the framework;
    third-party loggers stay at WARNING so DEBUG does not flood the output
    with library internals. Uvicorn keeps its own handlers and --log-level.
    """
    _tpl_str_own_prefixes: tuple[str, ...] = (
        *tpl_str_logger_prefixes,
        FRAMEWORK_LOGGER_PREFIX,
    )

    def _is_visible(log_record: logging.LogRecord) -> bool:
        if log_record.name.startswith(_tpl_str_own_prefixes):
            return True
        return log_record.levelno >= logging.WARNING

    _formatter: logging.Formatter = logging.Formatter(
        "%(asctime)s.%(msecs)03dZ %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    _formatter.converter = gmtime
    _handler: logging.StreamHandler[TextIO] = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(_formatter)
    _handler.addFilter(_is_visible)
    # The root level drops anything below the level; the filter then also
    # drops third-party records below WARNING.
    logging.basicConfig(level=enm_log_level.value, handlers=[_handler], force=True)
