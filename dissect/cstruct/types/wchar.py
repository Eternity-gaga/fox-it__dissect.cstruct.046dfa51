from __future__ import annotations

import sys
from typing import Any, BinaryIO

from dissect.cstruct.types.base import EOF, ArrayMetaType, BaseType


class WcharArray(str, BaseType, metaclass=ArrayMetaType):
    """Wide-character array type for reading and writing UTF-16 strings."""

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any]=None
        ) ->WcharArray:
        """Read a wide-character array from a stream."""
        count = cls.count if hasattr(cls, 'count') else EOF
        return Wchar._read_array(stream, count, context)

    @classmethod
    def _write(cls, stream: BinaryIO, data: str) ->int:
        """Write a wide-character array to a stream."""
        return Wchar._write(stream, data)

    @classmethod
    def default(cls) ->WcharArray:
        """Return default wide-character array value (empty string)."""
        return type.__call__(cls, "")


class Wchar(str, BaseType):
    """Wide-character type for reading and writing UTF-16 characters."""

    ArrayType = WcharArray

    __encoding_map__ = {
        "@": f"utf-16-{sys.byteorder[0]}e",
        "=": f"utf-16-{sys.byteorder[0]}e",
        "<": "utf-16-le",
        ">": "utf-16-be",
        "!": "utf-16-be",
    }

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any] = None) -> Wchar:
        return cls._read_array(stream, 1, context)

    @classmethod
    def _read_array(cls, stream: BinaryIO, count: int, context: dict[str, Any] = None) -> Wchar:
        if count == 0:
            return type.__call__(cls, "")

        if count != EOF:
            count *= 2

        data = stream.read(-1 if count == EOF else count)
        if count != EOF and len(data) != count:
            raise EOFError(f"Read {len(data)} bytes, but expected {count}")

        return type.__call__(cls, data.decode(cls.__encoding_map__[cls.cs.endian]))

    @classmethod
    def _read_0(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Wchar:
        """TODO: Implement this function"""
        encoding = cls.__encoding_map__[cls.cs.endian]
        buffer = bytearray()
    
        while True:
            # Read 2 bytes at a time (UTF-16 character)
            char_bytes = stream.read(2)
            if not char_bytes or len(char_bytes) != 2:
                raise EOFError("Unexpected EOF while reading null-terminated string")
        
            # Check for null terminator (two zero bytes)
            if char_bytes == b'\x00\x00':
                break
            
            buffer.extend(char_bytes)
    
        return type.__call__(cls, buffer.decode(encoding))

    @classmethod
    def _write(cls, stream: BinaryIO, data: str) -> int:
        return stream.write(data.encode(cls.__encoding_map__[cls.cs.endian]))

    @classmethod
    def default(cls) -> Wchar:
        return type.__call__(cls, "\x00")
