from __future__ import annotations

import sys
from typing import Any, BinaryIO

from dissect.cstruct.types.base import EOF, ArrayMetaType, BaseType


class WcharArray(str, BaseType, metaclass=ArrayMetaType):
    """Wide-character array type for reading and writing UTF-16 strings."""

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any] = None) -> WcharArray:
        return type.__call__(cls, ArrayMetaType._read(cls, stream, context))

    @classmethod
    def _write(cls, stream: BinaryIO, data: str) -> int:
        if cls.null_terminated:
            data += "\x00"
        return stream.write(data.encode(Wchar.__encoding_map__[cls.cs.endian]))

    @classmethod
    def default(cls) -> WcharArray:
        return type.__call__(cls, "\x00" * (0 if cls.dynamic or cls.null_terminated else cls.num_entries))


class Wchar(str, BaseType):
    """Wide-character type for reading and writing UTF-16 characters."""
    ArrayType = WcharArray
    __encoding_map__ = {'@': f'utf-16-{sys.byteorder[0]}e', '=':
        f'utf-16-{sys.byteorder[0]}e', '<': 'utf-16-le', '>': 'utf-16-be',
        '!': 'utf-16-be'}

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Wchar:
        """Read a single UTF-16 character from the stream."""
        encoding = cls.__encoding_map__[cls.cs.endian]
        data = stream.read(2)
        if len(data) != 2:
            raise EOF("Not enough data to read Wchar")
        return cls(data.decode(encoding))

    @classmethod
    def _read_array(cls, stream: BinaryIO, count: int, context: dict[str,
        Any]=None) ->Wchar:
        """Read multiple UTF-16 characters (an array) from the stream."""
        encoding = cls.__encoding_map__[cls.cs.endian]
        data = stream.read(2 * count)
        if len(data) != 2 * count:
            raise EOF("Not enough data to read Wchar array")
        return cls(data.decode(encoding))

    @classmethod
    def _read_0(cls, stream: BinaryIO, context: dict[str, Any]=None) ->Wchar:
        """Read a null-terminated UTF-16 string from the stream."""
        encoding = cls.__encoding_map__[cls.cs.endian]
        buffer = bytearray()
        while True:
            data = stream.read(2)
            if len(data) != 2:
                raise EOF("Unexpected EOF while reading null-terminated Wchar")
            buffer.extend(data)
            if data == b'\x00\x00':
                break
        return cls(buffer.decode(encoding).rstrip('\x00'))

    @classmethod
    def _write(cls, stream: BinaryIO, data: str) ->int:
        """Write a UTF-16 string to the stream."""
        encoding = cls.__encoding_map__[cls.cs.endian]
        encoded = data.encode(encoding)
        return stream.write(encoded)

    @classmethod
    def default(cls) ->Wchar:
        """Return a default null character."""
        return cls('\x00')
