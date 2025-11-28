from __future__ import annotations

import io
from contextlib import contextmanager
from functools import lru_cache
from operator import attrgetter
from textwrap import dedent
from types import FunctionType
from typing import Any, BinaryIO, Callable, ContextManager

from dissect.cstruct.bitbuffer import BitBuffer
from dissect.cstruct.types.base import BaseType, MetaType
from dissect.cstruct.types.enum import EnumMetaType
from dissect.cstruct.types.pointer import Pointer


class Field:
    """Structure field."""

    def __init__(self, name: str, type_: MetaType, bits: int = None, offset: int = None):
        self.name = name
        self.type = type_
        self.bits = bits
        self.offset = offset
        self.alignment = type_.alignment or 1

    def __repr__(self) -> str:
        bits_str = f" : {self.bits}" if self.bits else ""
        return f"<Field {self.name} {self.type.__name__}{bits_str}>"


class StructureMetaType(MetaType):
    """Base metaclass for cstruct structure type classes."""
    fields: dict[str, Field]
    """Mapping of field names to :class:`Field` objects, including "folded" fields from anonymous structures."""
    lookup: dict[str, Field]
    """Mapping of "raw" field names to :class:`Field` objects. E.g. holds the anonymous struct and not its fields."""
    __fields__: list[Field]
    """List of :class:`Field` objects for this structure. This is the structures' Single Source Of Truth."""
    __align__: bool
    __anonymous__: bool
    __updating__ = False
    __compiled__ = False

    def __new__(metacls, name: str, bases: tuple[type, ...], classdict: dict[str, Any]) -> MetaType:
        """Create a new structure type."""
        if "__fields__" not in classdict:
            classdict["__fields__"] = []
            classdict["__align__"] = False
            classdict["__anonymous__"] = False

        cls = super().__new__(metacls, name, bases, classdict)
        cls.fields = {}
        cls.lookup = {}

        if not cls.__anonymous__:
            cls._update_fields(cls.__fields__, cls.__align__, classdict)

        return cls

    def __call__(cls, *args, **kwargs) -> Structure:
        """Create a new instance of this structure."""
        obj = super().__call__()
        values = {}

        if args and len(args) == 1 and isinstance(args[0], dict):
            values.update(args[0])
        elif args:
            for i, field in enumerate(cls.__fields__):
                if i < len(args):
                    values[field.name] = args[i]

        values.update(kwargs)
        object.__setattr__(obj, "_values", values)
        return obj

    def _update_fields(cls, fields: list[Field], align: bool = False, classdict: dict[str, Any] | None = None) -> None:
        """Update the fields of this structure."""
        if cls.__updating__:
            return

        cls.__updating__ = True
        try:
            size, alignment = cls._calculate_size_and_offsets(fields, align)
            cls.size = size
            cls.alignment = alignment

            cls.fields.clear()
            cls.lookup.clear()

            for field in fields:
                cls.fields[field.name] = field
                cls.lookup[field.name] = field

            if classdict is not None:
                for field in fields:
                    if field.name not in classdict:
                        classdict[field.name] = None
        finally:
            cls.__updating__ = False

    def _calculate_size_and_offsets(cls, fields: list[Field], align: bool = False) -> tuple[int | None, int]:
        """Calculate field offsets and total structure size."""
        size = 0
        alignment = 0
        dynamic = False

        for field in fields:
            field.offset = None if dynamic else size
            field_size = len(field.type) if not dynamic else None

            if field_size is None:
                dynamic = True
                continue

            if field.bits:
                field_size = (field.bits + 7) // 8

            if field.offset is not None:
                size = field.offset + field_size

            alignment = max(field.alignment, alignment)

        if align and size is not None:
            size += -size & (alignment - 1)

        cls.dynamic = dynamic
        return size, alignment

    def _read(cls, stream: BinaryIO, context: dict[str, Any] = None) -> Structure:
        """Read structure from stream."""
        if cls.size is None:
            offset = stream.tell()
            buf = stream
        else:
            offset = 0
            buf = io.BytesIO(stream.read(cls.size))

        result = {}
        for field in cls.__fields__:
            if field.offset is not None:
                buf.seek(offset + field.offset)

            if field.bits:
                bitbuf = BitBuffer(buf)
                value = bitbuf.read(field.bits)
            else:
                value = field.type._read(buf, result)

            result[field.name] = value

        return cls(**result)

    def _read_0(cls, stream: BinaryIO, context: dict[str, Any] = None) -> list[Structure]:
        """Read null-terminated array of structures from stream."""
        result = []
        while True:
            obj = cls._read(stream, context)
            if not any(obj._values.values()):
                break
            result.append(obj)
        return result

    def _write(cls, stream: BinaryIO, data: Structure) -> int:
        """Write structure to stream."""
        offset = stream.tell()
        for field in cls.__fields__:
            if field.offset is not None:
                stream.seek(offset + field.offset)

            value = getattr(data, field.name)
            if field.bits:
                bitbuf = BitBuffer(stream)
                bitbuf.write(field.bits, value)
            else:
                field.type._write(stream, value)

        if cls.size is not None:
            stream.seek(offset + cls.size)

        return len(cls)

    def add_field(cls, name: str, type_: BaseType, bits: int | None = None, offset: int | None = None) -> None:
        """Add a field to this structure."""
        field = Field(name, type_, bits, offset)
        cls.__fields__.append(field)
        cls._update_fields(cls.__fields__, cls.__align__)

    @contextmanager
    def start_update(cls) -> ContextManager:
        """Context manager for batch field updates."""
        cls.__updating__ = True
        try:
            yield
        finally:
            cls.__updating__ = False
            cls._update_fields(cls.__fields__, cls.__align__)

    def commit(cls) -> None:
        """Commit pending field updates."""
        cls._update_fields(cls.__fields__, cls.__align__)


class Structure(BaseType, metaclass=StructureMetaType):
    """Base class for cstruct structure type classes."""

    _values: dict[str, Any]
    _sizes: dict[str, int]

    def __len__(self) -> int:
        return len(self.dumps())

    def __bytes__(self) -> bytes:
        return self.dumps()

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)

    def __repr__(self) -> str:
        values = [
            f"{k}={hex(self[k]) if (issubclass(f.type, int) and not issubclass(f.type, Pointer)) else repr(self[k])}"
            for k, f in self.__class__.fields.items()
        ]
        return f"<{self.__class__.__name__} {' '.join(values)}>"


class UnionMetaType(StructureMetaType):
    """Base metaclass for cstruct union type classes."""

    def __call__(cls, *args, **kwargs) -> Union:
        obj = super().__call__(*args, **kwargs)
        if kwargs:
            # Calling with kwargs means we are initializing with values
            # Proxify all values
            obj._proxify()
        return obj

    def _calculate_size_and_offsets(cls, fields: list[Field], align: bool = False) -> tuple[int | None, int]:
        size = 0
        alignment = 0

        for field in fields:
            if size is not None:
                try:
                    size = max(len(field.type), size)
                except TypeError:
                    size = None

            alignment = max(field.alignment, alignment)

        if align and size is not None:
            # Add "tail padding" if we need to align
            # This bit magic rounds up to the next alignment boundary
            # E.g. offset = 3; alignment = 8; -offset & (alignment - 1) = 5
            size += -size & (alignment - 1)

        return size, alignment

    def _read_fields(cls, stream: BinaryIO, context: dict[str, Any] = None) -> tuple[dict[str, Any], dict[str, int]]:
        result = {}
        sizes = {}

        if cls.size is None:
            offset = stream.tell()
            buf = stream
        else:
            offset = 0
            buf = io.BytesIO(stream.read(cls.size))

        for field in cls.__fields__:
            field_type = cls.cs.resolve(field.type)

            start = 0
            if field.offset is not None:
                start = field.offset

            buf.seek(offset + start)
            value = field_type._read(buf, result)

            sizes[field.name] = buf.tell() - start
            result[field.name] = value

        return result, sizes

    def _read(cls, stream: BinaryIO, context: dict[str, Any] = None) -> Union:
        if cls.size is None:
            start = stream.tell()
            result, sizes = cls._read_fields(stream, context)
            size = stream.tell() - start
            stream.seek(start)
            buf = stream.read(size)
        else:
            result = {}
            sizes = {}
            buf = stream.read(cls.size)

        obj: Union = cls(**result)
        object.__setattr__(obj, "_values", result)
        object.__setattr__(obj, "_sizes", sizes)
        object.__setattr__(obj, "_buf", buf)

        if cls.size is not None:
            obj._update()

        return obj

    def _write(cls, stream: BinaryIO, data: Union) -> int:
        offset = stream.tell()
        expected_offset = offset + len(cls)

        # Sort by largest field
        fields = sorted(cls.__fields__, key=lambda e: len(e.type), reverse=True)
        anonymous_struct = False

        # Try to write by largest field
        for field in fields:
            if isinstance(field.type, StructureMetaType) and field.type.__anonymous__:
                # Prefer to write regular fields initially
                anonymous_struct = field.type
                continue

            # Skip empty values
            if (value := getattr(data, field.name)) is None:
                continue

            # We have a value, write it
            field.type._write(stream, value)
            break

        # If we haven't written anything yet and we initially skipped an anonymous struct, write it now
        if stream.tell() == offset and anonymous_struct:
            anonymous_struct._write(stream, data)

        # If we haven't filled the union size yet, pad it
        if remaining := expected_offset - stream.tell():
            stream.write(b"\x00" * remaining)

        return stream.tell() - offset


class Union(Structure, metaclass=UnionMetaType):
    """Base class for cstruct union type classes."""

    _buf: bytes

    def __eq__(self, other: Any) -> bool:
        return self.__class__ is other.__class__ and bytes(self) == bytes(other)

    def __setattr__(self, attr: str, value: Any) -> None:
        if self.__class__.dynamic:
            raise NotImplementedError("Modifying a dynamic union is not yet supported")

        super().__setattr__(attr, value)
        self._rebuild(attr)

    def _rebuild(self, attr: str) -> None:
        if (cur_buf := getattr(self, "_buf", None)) is None:
            cur_buf = b"\x00" * self.__class__.size

        buf = io.BytesIO(cur_buf)
        field = self.__class__.fields[attr]
        if field.offset:
            buf.seek(field.offset)
        field.type._write(buf, getattr(self, attr))

        object.__setattr__(self, "_buf", buf.getvalue())
        self._update()

    def _update(self) -> None:
        result, sizes = self.__class__._read_fields(io.BytesIO(self._buf))
        self.__dict__.update(result)
        object.__setattr__(self, "_values", result)
        object.__setattr__(self, "_sizes", sizes)

    def _proxify(self) -> None:
        def _proxy_structure(value: Structure) -> None:
            for field in value.__class__.__fields__:
                if issubclass(field.type, Structure):
                    nested_value = getattr(value, field.name)
                    proxy = UnionProxy(self, field.name, nested_value)
                    object.__setattr__(value, field.name, proxy)
                    _proxy_structure(nested_value)

        _proxy_structure(self)


class UnionProxy:
    __union__: Union
    __attr__: str
    __target__: Structure

    def __init__(self, union: Union, attr: str, target: Structure):
        object.__setattr__(self, "__union__", union)
        object.__setattr__(self, "__attr__", attr)
        object.__setattr__(self, "__target__", target)

    def __len__(self) -> int:
        return len(self.__target__.dumps())

    def __bytes__(self) -> bytes:
        return self.__target__.dumps()

    def __getitem__(self, item: str) -> Any:
        return getattr(self.__target__, item)

    def __repr__(self) -> str:
        return repr(self.__target__)

    def __getattr__(self, attr: str) -> Any:
        return getattr(self.__target__, attr)

    def __setattr__(self, attr: str, value: Any) -> None:
        setattr(self.__target__, attr, value)
        self.__union__._rebuild(self.__attr__)


def attrsetter(path: str) -> Callable[[Any], Any]:
    path, _, attr = path.rpartition(".")
    path = path.split(".")

    def _func(obj: Any, value: Any) -> Any:
        for name in path:
            obj = getattr(obj, name)
        setattr(obj, attr, value)

    return _func


def _codegen(func: FunctionType) -> FunctionType:
    # Inspired by https://github.com/dabeaz/dataklasses
    @lru_cache
    def make_func_code(num_fields: int) -> FunctionType:
        names = [f"_{n}" for n in range(num_fields)]
        exec(func(names), {}, d := {})
        return d.popitem()[1]

    return make_func_code


def _patch_args_and_attributes(func: FunctionType, fields: list[str], start: int = 0) -> FunctionType:
    return type(func)(
        func.__code__.replace(
            co_names=(*func.__code__.co_names[:start], *fields),
            co_varnames=("self", *fields),
        ),
        func.__globals__,
        argdefs=func.__defaults__,
    )


def _patch_setattr_args_and_attributes(func: FunctionType, fields: list[str], start: int = 0) -> FunctionType:
    return type(func)(
        func.__code__.replace(
            co_consts=(None, *fields),
            co_varnames=("self", *fields),
        ),
        func.__globals__,
        argdefs=func.__defaults__,
    )


def _patch_attributes(func: FunctionType, fields: list[str], start: int = 0) -> FunctionType:
    return type(func)(
        func.__code__.replace(co_names=(*func.__code__.co_names[:start], *fields)),
        func.__globals__,
    )


@_codegen
def _make__init__(fields: list[str]) ->str:
    """Generate an __init__ method that assigns field values to instance attributes."""
    field_args = ", ".join(f"{field}=None" for field in fields)
    field_assigns = "\n".join(f"    self.{field} = {field}" for field in fields)
    
    code = f"def __init__(self, {field_args}):\n"
    if field_assigns:
        code += field_assigns
    else:
        code += "    pass"
    return code


@_codegen
def _make_setattr__init__(fields: list[str]) -> str:
    field_args = ", ".join(f"{field} = None" for field in fields)
    field_init = "\n".join(f" object.__setattr__(self, {name!r}, {name})" for name in fields)

    code = f"def __init__(self{', ' + field_args if field_args else ''}):\n"
    return code + (field_init or " pass")


@_codegen
def _make__eq__(fields: list[str]) -> str:
    self_vals = ",".join(f"self.{name}" for name in fields)
    other_vals = ",".join(f"other.{name}" for name in fields)

    if self_vals:
        self_vals += ","
    if other_vals:
        other_vals += ","

    # In the future this could be a looser check, e.g. an __eq__ on the classes, which compares the fields
    code = f"""
    def __eq__(self, other):
        if self.__class__ is other.__class__:
            return ({self_vals}) == ({other_vals})
        return False
    """

    return dedent(code)


@_codegen
def _make__bool__(fields: list[str]) -> str:
    vals = ", ".join(f"self.{name}" for name in fields)

    code = f"""
    def __bool__(self):
        return any([{vals}])
    """

    return dedent(code)


@_codegen
def _make__hash__(fields: list[str]) -> str:
    vals = ", ".join(f"self.{name}" for name in fields)

    code = f"""
    def __hash__(self):
        return hash(({vals}))
    """

    return dedent(code)
