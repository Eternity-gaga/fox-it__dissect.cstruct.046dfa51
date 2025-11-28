from __future__ import annotations

from functools import lru_cache
from struct import Struct
from typing import Any, BinaryIO

from dissect.cstruct.types.base import EOF, BaseType


@lru_cache(1024)
def _struct(endian: str, packchar: str) -> Struct:
    return Struct(f"{endian}{packchar}")


class Packed(BaseType):
    """Packed type for Python struct (un)packing."""
    packchar: str

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any]=None) -> Packed:
        """Read a single packed value from the stream."""
        struct = _struct(cls.endian, cls.packchar)
        data = stream.read(struct.size)
        if len(data) != struct.size:
            raise EOF("End of stream reached")
        return struct.unpack(data)[0]

    @classmethod
    def _read_array(cls, stream: BinaryIO, count: int, context: dict[str, Any]=None) -> list[Packed]:
        """Read an array of packed values from the stream."""
        struct = _struct(cls.endian, cls.packchar)
        data = stream.read(struct.size * count)
        if len(data) != struct.size * count:
            raise EOF("End of stream reached")
        return list(struct.unpack(data))

    @classmethod
    def _read_0(cls, stream: BinaryIO, context: dict[str, Any]=None) -> Packed:
        """Read a null-terminated array of packed values from the stream."""
        result = []
        struct = _struct(cls.endian, cls.packchar)
        while True:
            data = stream.read(struct.size)
            if len(data) != struct.size:
                raise EOF("End of stream reached")
            value = struct.unpack(data)[0]
            if value == 0:
                break
            result.append(value)
        return result

    @classmethod
    def _write(cls, stream: BinaryIO, data: Packed) -> int:
        """Write a single packed value to the stream."""
        struct = _struct(cls.endian, cls.packchar)
        return stream.write(struct.pack(data))

    @classmethod
    def _write_array(cls, stream: BinaryIO, data: list[Packed]) -> int:
        """Write an array of packed values to the stream."""
        struct = _struct(cls.endian, cls.packchar)
        return stream.write(struct.pack(*data))
