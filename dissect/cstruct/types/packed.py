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
    def _read(cls, stream: BinaryIO, context: dict[str, Any] = None) -> Packed:
        return cls._read_array(stream, 1, context)[0]

    @classmethod
    def _read_array(cls, stream: BinaryIO, count: int, context: dict[str, Any]=None
        ) ->list[Packed]:
        """TODO: Implement this function"""
        fmt = _struct(cls.cs.endian, f"{count}{cls.packchar}")
        data = stream.read(cls.size * count)
    
        if len(data) != cls.size * count:
            raise EOFError(f"Read {len(data)} bytes, but expected {cls.size * count}")
    
        return [cls.__new__(cls, value) for value in fmt.unpack(data)]

    @classmethod
    def _read_0(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Packed:
        """TODO: Implement this function"""
        return cls.__new__(cls, 0)

    @classmethod
    def _write(cls, stream: BinaryIO, data: Packed) -> int:
        return stream.write(_struct(cls.cs.endian, cls.packchar).pack(data))

    @classmethod
    def _write_array(cls, stream: BinaryIO, data: list[Packed]) -> int:
        return stream.write(_struct(cls.cs.endian, f"{len(data)}{cls.packchar}").pack(*data))
