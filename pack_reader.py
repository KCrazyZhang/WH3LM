"""Read-only PACK directory reader for WH3LM.

Implementation based on the binary layout documented by TotalWar-Modding/docs
(pack file format) and the existing WH3LM supported-format contract. Payloads
are not decompressed or extracted here. Unknown/encrypted formats fail closed.
"""
from __future__ import annotations

import io
import os
import struct
from dataclasses import dataclass
from pathlib import Path

_SIGNATURES = tuple(f'PFH{i}'.encode('ascii') for i in range(2, 7))
_MAX_DIRECTORY = 128 * 1024 * 1024


@dataclass(frozen=True)
class PackLayout:
    magic: bytes
    type_and_flags: int
    dependency_count: int
    dependency_size: int
    file_count: int
    file_index_size: int
    header_size: int


@dataclass(frozen=True)
class PackIndexEntry:
    name: str
    offset: int
    size: int
    compressed: bool


class _InvalidDirectory(ValueError):
    pass


def _exact(stream, size):
    block = stream.read(size)
    if len(block) != size:
        raise _InvalidDirectory('truncated PACK directory')
    return block


def _header(stream, total):
    signature = stream.read(4)
    origin = 0
    if signature.startswith(b'MFH'):
        stream.seek(8)
        signature = stream.read(4)
        origin = 8
    if signature not in _SIGNATURES:
        return None
    fields = struct.unpack('<5I', _exact(stream, 20))
    flags, dep_count, dep_bytes, files, index_bytes = fields
    version = int(chr(signature[-1]))
    stamp_bytes = 8 if version in (2, 3) else 4
    extension = 280 if version == 6 else (20 if flags & 0x100 else 0)
    end = origin + 24 + stamp_bytes + extension
    if max(dep_bytes, index_bytes) > _MAX_DIRECTORY or end + dep_bytes + index_bytes > total:
        raise _InvalidDirectory('PACK directory extends beyond file or size limit')
    return PackLayout(signature, *fields, end)


def read_pack_layout(path: Path) -> PackLayout | None:
    """Return metadata for supported untruncated headers, otherwise None."""
    try:
        with Path(path).open('rb') as stream:
            return _header(stream, os.fstat(stream.fileno()).st_size)
    except (OSError, _InvalidDirectory):
        return None


def _entries(layout, block, payload_start, total):
    version = int(chr(layout.magic[-1]))
    stamp = (8 if version < 4 else 4) if layout.type_and_flags & 0x40 else 0
    compression = version >= 5
    metadata_size = 4 + stamp + int(compression)
    if layout.file_count > len(block) // (metadata_size + 2):
        raise _InvalidDirectory('impossible file count')
    # Interpret each length-prefixed record and NUL-terminated name separately.
    # BytesIO keeps directory positions independent of the actual PACK stream.
    directory = io.BytesIO(block)
    remaining = total - payload_start
    payload = payload_start
    for _ in range(layout.file_count):
        fixed = _exact(directory, metadata_size)
        size = int.from_bytes(fixed[:4], 'little')
        start = directory.tell()
        stop = block.find(b'\x00', start)
        if stop <= start or size > remaining:
            raise _InvalidDirectory('invalid file name or payload bounds')
        name = block[start:stop].decode('utf-8', errors='replace')
        directory.seek(stop + 1)
        yield PackIndexEntry(name, payload, size, bool(fixed[-1]) if compression else False)
        payload += size
        remaining -= size
    if directory.tell() != len(block):
        raise _InvalidDirectory('unexpected bytes after last index record')


def read_pack_index(path: Path) -> list[PackIndexEntry]:
    """Return offsets and lengths, never write to the original PACK."""
    path = Path(path)
    try:
        with path.open('rb') as stream:
            total = os.fstat(stream.fileno()).st_size
            layout = _header(stream, total)
            if layout is None:
                return []
            if layout.type_and_flags & 0x80:
                raise _InvalidDirectory('encrypted PACK index is unsupported')
            stream.seek(layout.header_size + layout.dependency_size)
            block = _exact(stream, layout.file_index_size)
            return list(_entries(layout, block, stream.tell(), total))
    except _InvalidDirectory as error:
        raise ValueError(f'Pack 索引无效：{path.name} ({error})') from error
