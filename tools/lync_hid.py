"""Read how Microsoft Lync drives USB phones, from its own DLL (static analysis, nothing runs).

Lync Basic 2013 (lyncentry.exe, Microsoft download centre) builds every HID report with the
Windows HidP_* functions, passing usage numbers, inside classes with readable log names
(CHidLcdEncoder, CLcdDisplay, CHidLedEncoder). Unpack the installer and point this at
LYNC.UC.DLL:

    7z x lyncentry.exe -oA && cabextract -d B A/lyncentryww.cab
    uv run --with pefile --with capstone python tools/lync_hid.py B/LYNC.UC.DLL hidcalls
    uv run --with pefile --with capstone python tools/lync_hid.py B/LYNC.UC.DLL func "CLcdDisplay::SetCallScreen"
    uv run --with pefile --with capstone python tools/lync_hid.py B/LYNC.UC.DLL func 0x180fc055c

hidcalls: every call into hid.dll, the function it sits in (by its log name) and the usage
          constants set up just before it.
func:     disassemble the function(s) that reference a log string, or the one at an address,
          with imports and strings annotated.
The README section "What Lync itself sends" has what came out of it.
"""
from __future__ import annotations

import bisect
import re
import struct
import sys
from collections import defaultdict

import capstone
import pefile

LEA_RIP = rb"[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]"


class Dll:
    def __init__(self, path: str):
        self.pe = pe = pefile.PE(path, fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                                               pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]])
        self.base = pe.OPTIONAL_HEADER.ImageBase
        self.data = pe.get_memory_mapped_image()
        self.funcs = sorted((f.struct.BeginAddress, f.struct.EndAddress) for f in pe.DIRECTORY_ENTRY_EXCEPTION)
        self.starts = [f[0] for f in self.funcs]
        text = next(s for s in pe.sections if s.Name.startswith(b".text"))
        self.t0 = text.VirtualAddress
        self.text = self.data[self.t0:self.t0 + text.Misc_VirtualSize]
        self.imports = {}
        for e in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
            for imp in e.imports:
                name = imp.name.decode() if imp.name else f"ord{imp.ordinal}"
                self.imports[imp.address - self.base] = f"{e.dll.decode()}!{name}"
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def func_of(self, rva: int):
        i = bisect.bisect_right(self.starts, rva) - 1
        return self.funcs[i] if i >= 0 and self.funcs[i][0] <= rva < self.funcs[i][1] else None

    def string_at(self, rva: int, limit: int = 120) -> str | None:
        raw = self.data[rva:rva + limit * 2]
        a = raw.split(b"\0", 1)[0]
        if len(a) >= 4 and all(32 <= c < 127 for c in a):
            return a.decode()[:limit]
        w = raw.decode("utf-16-le", "ignore").split("\0", 1)[0]
        if len(w) >= 4 and all(32 <= ord(c) < 127 for c in w):
            return "L" + w[:limit]
        return None

    def names_in(self, beg: int, end: int) -> list[str]:
        out = set()
        for m in re.finditer(LEA_RIP, self.data[beg:end]):
            off = beg + m.start()
            s = self.string_at(off + 7 + struct.unpack_from("<i", self.data, off + 3)[0])
            if s and "::" in s:
                out.add(s.lstrip("L"))
        return sorted(out)

    def disassemble(self, beg: int, end: int, limit: int = 600) -> None:
        for n, ins in enumerate(self.md.disasm(self.data[beg:end], self.base + beg)):
            note = ""
            m = re.search(r"\[rip ([+-]) (0x[0-9a-f]+)\]", ins.op_str)
            if m:
                tgt = ins.address + ins.size + int(m.group(2), 16) * (1 if m.group(1) == "+" else -1) - self.base
                note = self.imports.get(tgt) or (repr(self.string_at(tgt)) if self.string_at(tgt) else "")
            print(f"{ins.address:#x}: {ins.mnemonic:7} {ins.op_str}{'  ; ' + note if note else ''}")
            if n >= limit:
                print("... (cut)")
                break


def cmd_func(dll: Dll, needle: str) -> None:
    hits = set()
    if needle.startswith("0x"):
        f = dll.func_of(int(needle, 16) - dll.base)
        if f:
            hits.add(f)
    else:
        targets = {m.start() for enc in (needle.encode() + b"\0", needle.encode("utf-16-le") + b"\0\0")
                   for m in re.finditer(re.escape(enc), dll.data)}
        for m in re.finditer(LEA_RIP, dll.text):
            off = m.start()
            if dll.t0 + off + 7 + struct.unpack_from("<i", dll.text, off + 3)[0] in targets:
                f = dll.func_of(dll.t0 + off)
                if f:
                    hits.add(f)
    if not hits:
        sys.exit(f"nothing found for {needle!r}")
    for beg, end in sorted(hits):
        print(f"\n===== {dll.base + beg:#x} ({end - beg} bytes)  {' | '.join(dll.names_in(beg, end)[:3])}")
        dll.disassemble(beg, end)


def cmd_hidcalls(dll: Dll) -> None:
    hid = {rva: n.split("!", 1)[1] for rva, n in dll.imports.items() if n.lower().startswith("hid.dll!")}
    thunks, calls = {}, []
    for m in re.finditer(rb"\xff[\x25\x15]", dll.text):
        off = m.start()
        if off + 6 <= len(dll.text):
            tgt = dll.t0 + off + 6 + struct.unpack_from("<i", dll.text, off + 2)[0]
            if tgt in hid:
                (thunks.__setitem__(dll.t0 + off, hid[tgt]) if dll.text[off + 1] == 0x25
                 else calls.append((dll.t0 + off, hid[tgt])))
    for m in re.finditer(rb"\xe8", dll.text):
        off = m.start()
        if off + 5 <= len(dll.text):
            tgt = dll.t0 + off + 5 + struct.unpack_from("<i", dll.text, off + 1)[0]
            if tgt in thunks:
                calls.append((dll.t0 + off, thunks[tgt]))
    byfunc = defaultdict(list)
    for rva, name in calls:
        f = dll.func_of(rva)
        if not f:
            continue
        start = max(f[0], rva - 160)
        consts = []
        for i in list(dll.md.disasm(dll.data[start:rva + 5], dll.base + start))[-18:]:
            for c in re.findall(r"0x[0-9a-f]+", i.op_str):
                if 0xff00 <= int(c, 16) <= 0xffff:
                    consts.append(f"{i.op_str.split(',')[0].strip()}={c}")
        byfunc[f].append((rva, name, consts))
    for f in sorted(byfunc):
        print(f"\n### {dll.base + f[0]:#x}  {' | '.join(dll.names_in(*f)[:3])}")
        for rva, name, consts in sorted(byfunc[f]):
            print(f"  {dll.base + rva:#x} {name:28} {' '.join(consts)}")


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[2] not in ("hidcalls", "func") or (sys.argv[2] == "func" and len(sys.argv) < 4):
        sys.exit(__doc__)
    dll = Dll(sys.argv[1])
    cmd_hidcalls(dll) if sys.argv[2] == "hidcalls" else cmd_func(dll, sys.argv[3])


if __name__ == "__main__":
    main()
