from __future__ import annotations

from typing import Any, BinaryIO

from dissect.cstruct.types.base import BaseType
from dissect.cstruct.utils import ENDIANNESS_MAP


class Int(int, BaseType):
    """Integer type that can span an arbitrary amount of bytes."""

    signed: bool

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Int:
        """TODO: Implement this function"""
        data = stream.read(cls.size)
        if len(data) != cls.size:
            raise EOFError(f"Expected {cls.size} bytes, got {len(data)} bytes")
        value = int.from_bytes(data, ENDIANNESS_MAP[cls.cs.endian], signed=cls.signed)
        return cls(value)

    @classmethod
    def _read_0(cls, stream: BinaryIO, context: dict[str, Any] = None) -> Int:
        result = []

        while True:
            if (value := cls._read(stream, context)) == 0:
                break

            result.append(value)

        return result

    @classmethod
    def _write(cls, stream: BinaryIO, data: int) ->int:
        """TODO: Implement this function"""
        bytes_data = data.to_bytes(cls.size, ENDIANNESS_MAP[cls.cs.endian], signed=cls.signed)
        stream.write(bytes_data)
        return cls.size
