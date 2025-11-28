from __future__ import annotations

from typing import Any, BinaryIO

from dissect.cstruct.types.base import BaseType
from dissect.cstruct.utils import ENDIANNESS_MAP


class Int(int, BaseType):
    """Integer type that can span an arbitrary amount of bytes."""

    signed: bool

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any] = None) -> Int:
        data = stream.read(cls.size)

        if len(data) != cls.size:
            raise EOFError(f"Read {len(data)} bytes, but expected {cls.size}")

        return cls.from_bytes(data, ENDIANNESS_MAP[cls.cs.endian], signed=cls.signed)

    @classmethod
    def _read_0(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Int:
        """TODO: Implement this function"""
        data = bytearray()
        while True:
            byte = stream.read(1)
            if not byte or byte == b'\x00':
                break
            data.extend(byte)
    
        if not data:
            return cls(0)
    
        return cls.from_bytes(data, ENDIANNESS_MAP[cls.cs.endian], signed=cls.signed)

    @classmethod
    def _write(cls, stream: BinaryIO, data: int) -> int:
        return stream.write(data.to_bytes(cls.size, ENDIANNESS_MAP[cls.cs.endian], signed=cls.signed))
