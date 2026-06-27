#!/usr/bin/env python3
"""Parser/writer do formato .mod do Kenshi (FileType 16 e 17).

Porte fiel da spec do KenshiLib (nonniks/KenshiLib, ReverseEngineer.cs) para
Python puro, sem GUI — operável por linha de comando e por agentes de IA.

Regra de tradução (de ApplyToStrings): o texto exibido ao jogador são
  - Header.Description (FileType 16)
  - record.name
  - valores de record.string_fields
Nada mais é texto natural: string_id, filename_fields, instâncias, ids e refs
são identificadores e NÃO podem ser traduzidos sob risco de quebrar o mod.
"""
from __future__ import annotations
import struct
from dataclasses import dataclass, field
from typing import BinaryIO


class Reader:
    def __init__(self, f: BinaryIO):
        self.f = f

    def i32(self) -> int:
        return struct.unpack("<i", self.f.read(4))[0]

    def f32(self) -> float:
        return struct.unpack("<f", self.f.read(4))[0]

    def boolean(self) -> bool:
        return self.f.read(1) != b"\x00"

    def string(self) -> str:
        n = self.i32()
        return self.f.read(n).decode("utf-8")

    def raw(self, n: int) -> bytes:
        return self.f.read(n)

    def dict(self, read_value):
        n = self.i32()
        d = {}
        for _ in range(n):
            k = self.string()
            d[k] = read_value()
        return d


class Writer:
    def __init__(self, f: BinaryIO):
        self.f = f

    def i32(self, v: int):
        self.f.write(struct.pack("<i", v))

    def f32(self, v: float):
        self.f.write(struct.pack("<f", v))

    def boolean(self, v: bool):
        self.f.write(b"\x01" if v else b"\x00")

    def string(self, v: str):
        b = v.encode("utf-8")
        self.i32(len(b))
        self.f.write(b)

    def raw(self, b: bytes):
        self.f.write(b)

    def dict(self, d, write_value):
        self.i32(len(d))
        for k, v in d.items():
            self.string(k)
            write_value(v)


@dataclass
class Instance:
    id: str
    target: str
    t: tuple  # (tx, ty, tz)
    r: tuple  # (rw, rx, ry, rz)
    states: list


@dataclass
class Record:
    instance_count: int
    type_code: int
    id: int
    name: str
    string_id: str
    mod_data_type: int
    bool_fields: dict
    float_fields: dict
    long_fields: dict
    vec3_fields: dict
    vec4_fields: dict
    string_fields: dict
    filename_fields: dict
    extra_data_fields: dict  # key -> {key2 -> [int,int,int]}
    instances: list


@dataclass
class Header:
    file_type: int
    mod_version: int = 0
    author: str = ""
    description: str = ""
    dependencies: str = ""
    references: str = ""
    unknown_int: int = 0
    record_count: int = 0
    # FileType 17
    details_length: int = 0
    details: bytes = b""


@dataclass
class Mod:
    header: Header
    records: list = field(default_factory=list)
    leftover: bytes = b""


def parse_header(r: Reader) -> Header:
    ft = r.i32()
    h = Header(file_type=ft)
    if ft == 16:
        h.mod_version = r.i32()
        h.author = r.string()
        h.description = r.string()
        h.dependencies = r.string()
        h.references = r.string()
        h.unknown_int = r.i32()
        h.record_count = r.i32()
    elif ft == 17:
        h.details_length = r.i32()
        h.mod_version = r.i32()
        h.details = r.raw(h.details_length)
        h.record_count = r.i32()
    else:
        raise ValueError(f"FileType inesperado: {ft}")
    return h


def write_header(w: Writer, h: Header):
    w.i32(h.file_type)
    if h.file_type == 16:
        w.i32(h.mod_version)
        w.string(h.author)
        w.string(h.description)
        w.string(h.dependencies)
        w.string(h.references)
        w.i32(h.unknown_int)
        w.i32(h.record_count)
    elif h.file_type == 17:
        w.i32(h.details_length)
        w.i32(h.mod_version)
        w.raw(h.details)
        w.i32(h.record_count)


def parse_record(r: Reader) -> Record:
    instance_count = r.i32()
    type_code = r.i32()
    rid = r.i32()
    name = r.string()
    string_id = r.string()
    mod_data_type = r.i32()
    bool_fields = r.dict(r.boolean)
    float_fields = r.dict(r.f32)
    long_fields = r.dict(r.i32)
    vec3_fields = r.dict(lambda: (r.f32(), r.f32(), r.f32()))
    vec4_fields = r.dict(lambda: (r.f32(), r.f32(), r.f32(), r.f32()))
    string_fields = r.dict(r.string)
    filename_fields = r.dict(r.string)
    extra = {}
    for _ in range(r.i32()):
        k1 = r.string()
        inner = {}
        for _ in range(r.i32()):
            k2 = r.string()
            inner[k2] = [r.i32(), r.i32(), r.i32()]
        extra[k1] = inner
    instances = []
    for _ in range(r.i32()):
        iid = r.string()
        target = r.string()
        t = (r.f32(), r.f32(), r.f32())
        rr = (r.f32(), r.f32(), r.f32(), r.f32())
        sc = r.i32()
        states = [r.string() for _ in range(sc)]
        instances.append(Instance(iid, target, t, rr, states))
    return Record(instance_count, type_code, rid, name, string_id,
                  mod_data_type, bool_fields, float_fields, long_fields,
                  vec3_fields, vec4_fields, string_fields, filename_fields,
                  extra, instances)


def write_record(w: Writer, rec: Record):
    w.i32(rec.instance_count)
    w.i32(rec.type_code)
    w.i32(rec.id)
    w.string(rec.name)
    w.string(rec.string_id)
    w.i32(rec.mod_data_type)
    w.dict(rec.bool_fields, w.boolean)
    w.dict(rec.float_fields, w.f32)
    w.dict(rec.long_fields, w.i32)
    w.dict(rec.vec3_fields, lambda v: [w.f32(x) for x in v])
    w.dict(rec.vec4_fields, lambda v: [w.f32(x) for x in v])
    w.dict(rec.string_fields, w.string)
    w.dict(rec.filename_fields, w.string)
    w.i32(len(rec.extra_data_fields))
    for k1, inner in rec.extra_data_fields.items():
        w.string(k1)
        w.i32(len(inner))
        for k2, triple in inner.items():
            w.string(k2)
            for x in triple:
                w.i32(x)
    w.i32(len(rec.instances))
    for ins in rec.instances:
        w.string(ins.id)
        w.string(ins.target)
        for x in ins.t:
            w.f32(x)
        for x in ins.r:
            w.f32(x)
        w.i32(len(ins.states))
        for s in ins.states:
            w.string(s)


def load(path: str) -> Mod:
    with open(path, "rb") as f:
        r = Reader(f)
        h = parse_header(r)
        records = [parse_record(r) for _ in range(h.record_count)]
        leftover = f.read()
    return Mod(h, records, leftover)


def save(mod: Mod, path: str):
    with open(path, "wb") as f:
        w = Writer(f)
        write_header(w, mod.header)
        for rec in mod.records:
            write_record(w, rec)
        if mod.leftover:
            w.raw(mod.leftover)


def iter_translatable(mod: Mod):
    """Gera (locator, texto) de cada string traduzível. locator reaplica a tradução."""
    if mod.header.file_type == 16 and mod.header.description:
        yield ("header.description", mod.header.description)
    for ri, rec in enumerate(mod.records):
        if rec.name:
            yield (f"r{ri}.name", rec.name)
        for k in rec.string_fields:
            v = rec.string_fields[k]
            if v:
                yield (f"r{ri}.sf.{k}", v)


def apply_translation(mod: Mod, locator: str, new_text: str):
    if locator == "header.description":
        mod.header.description = new_text
        return
    ri_part, rest = locator.split(".", 1)
    ri = int(ri_part[1:])
    rec = mod.records[ri]
    if rest == "name":
        rec.name = new_text
    elif rest.startswith("sf."):
        rec.string_fields[rest[3:]] = new_text


if __name__ == "__main__":
    import sys
    if len(sys.argv) >= 3 and sys.argv[1] == "roundtrip":
        m = load(sys.argv[2])
        save(m, "/tmp/_rt.mod")
        a = open(sys.argv[2], "rb").read()
        b = open("/tmp/_rt.mod", "rb").read()
        print("OK byte-exato" if a == b else f"DIVERGE: {len(a)} vs {len(b)} bytes")
