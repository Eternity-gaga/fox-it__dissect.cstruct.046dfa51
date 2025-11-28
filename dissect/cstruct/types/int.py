from __future__ import annotations

from typing import Any, BinaryIO

from dissect.cstruct.types.base import BaseType
from dissect.cstruct.utils import ENDIANNESS_MAP


class Int(int, BaseType):
    """Integer type that can span an arbitrary amount of bytes."""
    signed: bool

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Int:
        """Read an integer from the stream."""
        endian = ENDIANNESS_MAP[cls.cs.endian]
        data = stream.read(cls.size)
        if len(data) != cls.size:
            raise EOFError(f"Expected {cls.size} bytes, got {len(data)} bytes")
        return cls.from_bytes(data, endian, signed=cls.signed)

    @classmethod
    def _read_0(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Int:
        """Read a null-terminated integer from the stream."""
        # For integers, null-terminated might not make sense, so we'll just read normally
        return cls._read(stream, context)

    @classmethod
    def _write(cls, stream: BinaryIO, data: int) ->int:
        """Write an integer to the stream."""
        endian = ENDIANNESS_MAP[cls.cs.endian]
        stream.write(data.to_bytes(cls.size, endian, signed=cls.signed))
        return cls.size
