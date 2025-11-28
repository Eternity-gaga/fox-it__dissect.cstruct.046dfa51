from __future__ import annotations

from typing import TYPE_CHECKING, BinaryIO

if TYPE_CHECKING:
    from dissect.cstruct.types import BaseType


class BitBuffer:
    """Implements a bit buffer that can read and write bit fields."""

    def __init__(self, stream: BinaryIO, endian: str):
        self.stream = stream
        self.endian = endian
        self.buffer = 0
        self.bits_remaining = 0
        self.write_buffer = 0
        self.write_bits = 0

    def read(self, field_type: BaseType, bits: int) -> int:
        result = 0
        bits_needed = bits

        while bits_needed > 0:
            if self.bits_remaining == 0:
                byte = self.stream.read(1)
                if not byte:
                    raise EOFError("Unexpected end of stream")
                self.buffer = byte[0]
                self.bits_remaining = 8

            bits_available = min(bits_needed, self.bits_remaining)
            mask = (1 << bits_available) - 1

            if self.endian == "little":
                result |= (self.buffer & mask) << (bits - bits_needed)
                self.buffer >>= bits_available
            else:  # big endian
                result = (result << bits_available) | ((self.buffer >> (self.bits_remaining - bits_available)) & mask)

            self.bits_remaining -= bits_available
            bits_needed -= bits_available

        return result

    def write(self, field_type: BaseType, data: int, bits: int) -> None:
        mask = (1 << bits) - 1
        data &= mask

        if self.endian == "little":
            self.write_buffer |= (data << self.write_bits)
        else:  # big endian
            self.write_buffer = (self.write_buffer << bits) | data

        self.write_bits += bits

        while self.write_bits >= 8:
            byte = self.write_buffer & 0xff
            if self.endian == "little":
                self.write_buffer >>= 8
            else:  # big endian
                self.write_buffer >>= 8
            self.stream.write(bytes([byte]))
            self.write_bits -= 8

    def flush(self) -> None:
        if self.write_bits > 0:
            byte = self.write_buffer & ((1 << self.write_bits) - 1)
            self.stream.write(bytes([byte]))
            self.write_buffer = 0
            self.write_bits = 0

    def reset(self) -> None:
        self.buffer = 0
        self.bits_remaining = 0
        self.write_buffer = 0
        self.write_bits = 0
