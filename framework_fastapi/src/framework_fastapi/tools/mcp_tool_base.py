"""Shared foundation for MCP tool entry points."""

from framework_utility.log.logger_mixin import LoggerMixin


class McpToolBase(LoggerMixin):
    """Give MCP tool classes the shared logger, like ControllerBase for HTTP."""
