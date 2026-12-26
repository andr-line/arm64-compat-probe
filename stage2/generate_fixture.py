"""Build a tiny original Windows PE32 program, then prepare real translation inputs.

Run from the pinned recomp-kit root. No third-party game files are involved.
"""
from pathlib import Path
import hashlib
import shutil
import struct
import sys

BASE = 0x00400000
TEXT = 0x1000
DATA = 0x2000
IDATA = 0x3000
ENTRY = BASE + TEXT
RESULT = BASE + DATA
STATUS = RESULT + 4
FACTORY, DEVICE, SURFACE, LOCKED = (RESULT + x for x in (8, 12, 16, 20))
PRESENT, VERTICES = RESULT + 0x40, RESULT + 0x80
PID_IAT, D3D_IAT = BASE + IDATA + 0x120, BASE + IDATA + 0x128

def dw(n): return struct.pack("<I", n)
def align(n, a): return (n + a - 1) & ~(a - 1)

# Emit actual x86 instructions. Every external call uses an IAT address or
# a guest COM vtable. No native call is made directly by the guest fixture.
code = bytearray()
branches = []
def emit(raw, *values):
    code.extend(bytes.fromhex(raw))
    for n in values: code.extend(dw(n))
def push(n): emit("68", n)
def call_iat(addr): emit("ff15", addr)
def load(addr): emit("a1", addr)
def store(addr): emit("a3", addr)
def mark(n): emit("c705", RESULT, n)
def fail_if(zero):
    code.extend(bytes.fromhex("0f84" if zero else "0f85"))
    branches.append(len(code))
    code.extend(b"\0" * 4)
def test_eax(zero):
    store(STATUS)
    emit("85c0")
    fail_if(zero)
def method(ptr, slot, *args):
    for n in reversed(args): push(n)
    load(ptr)
    emit("50 8b10 ff92", slot * 4)
def hr(ptr, slot, *args):
    method(ptr, slot, *args)
    test_eax(False)
def pixel():
    # IDirect3DSurface9::LockRect, then sample (1,1) using returned pitch.
    hr(SURFACE, 13, LOCKED, 0, 0x10) # D3DLOCK_READONLY
    load(LOCKED + 4)
    test_eax(True)
    emit("0305", LOCKED) # add eax,[pitch]
    emit("8b4004 25", 0x00ffffff) # pixel x=1, omit alpha
    store(STATUS)
def check_pixel(rgb):
    emit("3d", rgb)
    fail_if(False)
    hr(SURFACE, 14)

# Each completed milestone is written in the guest's own data segment.
call_iat(PID_IAT)
test_eax(True)
mark(1)
push(32) # D3D_SDK_VERSION
call_iat(D3D_IAT)
test_eax(True)
store(FACTORY)
method(FACTORY, 4) # GetAdapterCount
test_eax(True)
mark(2)
hr(FACTORY, 16, 0, 1, 0x1234, 0x20, PRESENT, DEVICE)
load(DEVICE)
test_eax(True)
mark(3)
hr(DEVICE, 43, 0, 0, 1, 0xff1266aa, 0x3f800000, 0)
hr(DEVICE, 18, 0, 0, 0, SURFACE)
load(SURFACE)
test_eax(True)
pixel()
check_pixel(0x1266aa)
mark(4)
# A pretransformed, diffuse-color triangle: fixed-function D3D9.
hr(DEVICE, 57, 7, 0)  # ZENABLE
hr(DEVICE, 57, 22, 1) # CULLMODE = NONE
hr(DEVICE, 57, 137, 0) # LIGHTING
hr(DEVICE, 89, 0x44) # D3DFVF_XYZRHW | D3DFVF_DIFFUSE
hr(DEVICE, 41) # BeginScene
hr(DEVICE, 83, 4, 1, VERTICES, 20)
hr(DEVICE, 42) # EndScene
pixel()
check_pixel(0x00ff00)
mark(5)
method(SURFACE, 2)
method(DEVICE, 2)
method(FACTORY, 2)
mark(6)
emit("31c0 c3") # success and return to runtime's entry-point sentinel
failure = len(code)
emit("b8", 1)
emit("c3")
for off in branches:
    struct.pack_into("<i", code, off, failure - (off + 4))
assert len(code) < 0x1000

data = bytearray(0x200)
# 56-byte D3DPRESENT_PARAMETERS. Windowed, 8x8, one backbuffer,
# D3DFMT_A8R8G8B8, no automatic depth buffer.
struct.pack_into("<14I", data, 0x40, 8, 8, 21, 1, 0, 0, 1, 0x1234, 1, 0, 0, 0, 0, 0)
for i, (x,y) in enumerate(((0.,0.),(8.,0.),(0.,8.))):
    struct.pack_into("<4fI", data, 0x80 + 20*i, x,y,0.5,1.,0xff00ff00)
idata = bytearray(0x200)
for idx, (dll, name, dlloff, nameoff, ilt, iat) in enumerate((
    (b"KERNEL32.dll",b"GetCurrentProcessId",0x60,0x90,0x100,0x120),
    (b"d3d9.dll",b"Direct3DCreate9",0x70,0xb0,0x108,0x128),
)):
    struct.pack_into("<5I",idata,idx*20,IDATA+ilt,0,0,IDATA+dlloff,IDATA+iat)
    idata[dlloff:dlloff+len(dll)+1] = dll + b"\0"
    idata[nameoff:nameoff+len(name)+3] = b"\0\0" + name + b"\0"
    struct.pack_into("<I",idata,ilt,IDATA+nameoff)
    struct.pack_into("<I",idata,iat,IDATA+nameoff)

headers = bytearray(0x200)
headers[:2] = b"MZ"
struct.pack_into("<I",headers,0x3c,0x80)
headers[0x80:0x84] = b"PE\0\0"
struct.pack_into("<HHIIIHH",headers,0x84,0x14c,3,0,0,0,224,0x103)
o = 0x98
struct.pack_into("<HBBIIIIII",headers,o,0x10b,14,0,align(len(code),0x200),0x400,0,TEXT,TEXT,DATA)
struct.pack_into("<III",headers,o+28,BASE,0x1000,0x200)
struct.pack_into("<6H",headers,o+40,4,0,0,0,4,0)
struct.pack_into("<IIIHH",headers,o+56,0x4000,0x200,0,2,0)
struct.pack_into("<6I",headers,o+72,0x100000,0x1000,0x100000,0x1000,0,16)
struct.pack_into("<II",headers,o+96+8,IDATA,60)
struct.pack_into("<II",headers,o+96+12*8,IDATA+0x120,16)
sections = [(b".text",TEXT,code,0x60000020),(b".data",DATA,data,0xc0000040),(b".idata",IDATA,idata,0xc0000040)]
raw = bytearray()
for i,(name,rva,contents,flags) in enumerate(sections):
    n = align(len(contents),0x200)
    struct.pack_into("<8s6I2HI",headers,o+224+40*i,name,len(contents),rva,n,0x200+len(raw),0,0,0,0,flags)
    raw.extend(contents)
    raw.extend(b"\0"*(n-len(contents)))
binary = bytes(headers+raw)

root = Path.cwd()
game = root / "games/peprobe"
game.mkdir(exist_ok=True)
original = game / "original"
original.mkdir(exist_ok=True)
exe = original / "PEPROBE.EXE"
exe.write_bytes(binary)
sha = hashlib.sha256(binary).hexdigest()
config = (root/"games/stub/game.toml").read_text().replace('id = "stub"', 'id = "peprobe"').replace('name = "Stub Game"', 'name = "ARM64 Probe 2"').replace('app_name = "StubRecomp"', 'app_name = "ARM64Probe"').replace('bundle_id = "dev.recompkit.stub"', 'bundle_id = "dev.recompkit.arm64probe"').replace("STUB.EXE","PEPROBE.EXE").replace("0"*64,sha).replace("C:\\Stub","C:\\Probe")
# Stub's hook locations are only placeholders. Keep them outside our .text.
for old, new in (("0x00401100", "0x00501100"), ("0x00401200", "0x00501200"), ("0x00401300", "0x00501300")):
    config = config.replace(old, new)
(game/"game.toml").write_text(config)
shutil.copyfile(root/"games/stub/globals.toml",game/"globals.toml")

# Export precisely the program we generated, through the kit's own Capstone
# listing conversion, then use its normal translation driver in CI.
sys.path.insert(0,str(root/"tools/recomp"))
import translate as T
image = T.Image(str(exe))
assert image.base == BASE
assert image.iat_names == {PID_IAT: "GetCurrentProcessId", D3D_IAT: "Direct3DCreate9"}, image.iat_names
image.md.detail = True
insns = list(image.md.disasm(code,ENTRY))
assert sum(i.size for i in insns) == len(code)
listing = game/"analysis/PEPROBE.EXE"
(listing/"functions").mkdir(parents=True,exist_ok=True)
(listing/"functions.tsv").write_text(f"address\tname\tsize\n{ENTRY:08x}\tprobe_entry\t{len(code)}\n")
(listing/"functions"/f"{ENTRY:08x}.asm").write_text("\n".join(image.to_insn(i).raw for i in insns)+"\n")
print(f"Original PE32 fixture: {len(binary)} bytes; {len(insns)} instructions; SHA256 {sha}")
print("Imports:",image.iat_names)
