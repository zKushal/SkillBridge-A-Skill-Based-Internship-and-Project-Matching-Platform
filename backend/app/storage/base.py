"""Storage abstraction so local disk can later be swapped for S3-compatible storage."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import BinaryIO, Iterator


class StorageBackend(ABC):
    @abstractmethod
    def save(self, key: str, data: bytes) -> None: ...

    @abstractmethod
    def open(self, key: str) -> BinaryIO: ...

    @abstractmethod
    def read(self, key: str) -> bytes: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    def iter_chunks(self, key: str, chunk: int = 64 * 1024) -> Iterator[bytes]:
        with self.open(key) as fh:
            while True:
                b = fh.read(chunk)
                if not b:
                    break
                yield b
