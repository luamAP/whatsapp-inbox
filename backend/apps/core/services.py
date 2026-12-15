from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

from django.db import transaction


class BaseService(ABC):
    """Base service encapsulating atomic execution and post-commit callbacks."""

    def __init__(self) -> None:
        self._post_commit_callbacks: list[Callable[[], Any]] = []

    def register_post_commit(self, callback: Callable[[], Any]) -> None:
        self._post_commit_callbacks.append(callback)

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        self._post_commit_callbacks = []
        with transaction.atomic():
            result = self._run(*args, **kwargs)
            for callback in self._post_commit_callbacks:
                transaction.on_commit(callback)
            return result

    @abstractmethod
    def _run(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError
