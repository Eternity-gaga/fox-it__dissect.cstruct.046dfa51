from __future__ import annotations

from typing import TYPE_CHECKING, BinaryIO

if TYPE_CHECKING:
    from dissect.cstruct.types import BaseType


class BitBuffer:
    """Implements a bit buffer that can read and write bit fields."""

    def __init__(self, stream: BinaryIO, endian: str):
        self.stream = stream
        self.endian = endian

        self._type = None
        self._buffer = 0
        self._remaining = 0

    def read(self, field_type: BaseType, bits: int) ->int:
        """TODO: Implement this function"""
        if self._remaining == 0 or self._type != field_type:
            if self._type:
                self.reset()
            self._buffer = field_type._read(self.stream)
            self._remaining = field_type.size * 8
            self._type = field_type

        if self.endian == "<":
            value = (self._buffer >> (self._remaining - bits)) & ((1 << bits) - 1)
        else:
            value = (self._buffer >> (field_type.size * 8 - self._remaining)) & ((1 << bits) - 1)

        self._remaining -= bits
        return value

    def write(self, field_type: BaseType, data: int, bits: int) -> None:
        if self._remaining == 0 or self._type != field_type:
            if self._type:
                self.flush()
            self._remaining = field_type.size * 8
            self._type = field_type

        if self.endian == "<":
            self._buffer |= data << (self._type.size * 8 - self._remaining)
        else:
            self._buffer |= data << (self._remaining - bits)

        self._remaining -= bits
        if self._remaining == 0:
            self.flush()

    def flush(self) -> None:
        self._type._write(self.stream, self._buffer)
        self._type = None
        self._remaining = 0
        self._buffer = 0

    def reset(self) -> None:
        self._type = None
        self._buffer = 0
        self._remaining = 0
