from __future__ import annotations

from typing import Any, BinaryIO

from dissect.cstruct.exceptions import NullPointerDereference
from dissect.cstruct.types.base import BaseType, MetaType
from dissect.cstruct.types.char import Char
from dissect.cstruct.types.void import Void


class Pointer(int, BaseType):
    """Pointer to some other type."""
    type: MetaType
    _stream: BinaryIO
    _context: dict[str, Any]
    _value: BaseType

    def __new__(cls, value: int, stream: BinaryIO, context: dict[str, Any]=None) -> Pointer:
        instance = super().__new__(cls, value)
        instance._stream = stream
        instance._context = context or {}
        instance._value = None
        return instance

    def __repr__(self) -> str:
        return f"<Pointer {int(self):#x} to {self.type.__name__}>"

    def __str__(self) -> str:
        return f"<Pointer {int(self):#x}>"

    def __getattr__(self, attr: str) -> Any:
        if self._value is None:
            self._value = self.dereference()
        return getattr(self._value, attr)

    def __add__(self, other: int) -> Pointer:
        return Pointer(int(self) + other, self._stream, self._context)

    def __sub__(self, other: int) -> Pointer:
        return Pointer(int(self) - other, self._stream, self._context)

    def __mul__(self, other: int) -> Pointer:
        return Pointer(int(self) * other, self._stream, self._context)

    def __floordiv__(self, other: int) -> Pointer:
        return Pointer(int(self) // other, self._stream, self._context)

    def __mod__(self, other: int) -> Pointer:
        return Pointer(int(self) % other, self._stream, self._context)

    def __pow__(self, other: int) -> Pointer:
        return Pointer(int(self) ** other, self._stream, self._context)

    def __lshift__(self, other: int) -> Pointer:
        return Pointer(int(self) << other, self._stream, self._context)

    def __rshift__(self, other: int) -> Pointer:
        return Pointer(int(self) >> other, self._stream, self._context)

    def __and__(self, other: int) -> Pointer:
        return Pointer(int(self) & other, self._stream, self._context)

    def __xor__(self, other: int) -> Pointer:
        return Pointer(int(self) ^ other, self._stream, self._context)

    def __or__(self, other: int) -> Pointer:
        return Pointer(int(self) | other, self._stream, self._context)

    @classmethod
    def _read(cls, stream: BinaryIO, context: dict[str, Any]=None) -> Pointer:
        address = cls.type._read(stream, context)
        return cls(address, stream, context)

    @classmethod
    def _write(cls, stream: BinaryIO, data: int) -> int:
        return cls.type._write(stream, data)

    def dereference(self) -> Any:
        if not int(self):
            raise NullPointerDereference("Cannot dereference NULL pointer")

        self._stream.seek(int(self))
        return self.type._read(self._stream, self._context)
