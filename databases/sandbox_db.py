"""
Sandbox DB - SQLite wrapper for sandbox beliefs and promotion log.

Note: This provides an alternative access pattern to SandboxManager.
SandboxManager is the primary interface; this module exists for direct DB access.
"""
from sandbox.sandbox_manager import SandboxManager

# SandboxDB is just an alias to SandboxManager for consistency with other database modules
SandboxDB = SandboxManager
