"""
backend/store/base.py
Abstract base class that all store implementations must satisfy.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any


class Store(ABC):

    @abstractmethod
    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        """Execute a SELECT and return rows as list of dicts."""

    @abstractmethod
    def execute(self, sql: str, params: tuple = ()) -> None:
        """Execute a DML statement (INSERT / UPDATE / DELETE)."""

    @abstractmethod
    def table(self, name: str) -> str:
        """Return the fully-qualified table reference for use in SQL."""

    @abstractmethod
    def health(self) -> dict[str, Any]:
        """Return a dict describing the backend status."""
