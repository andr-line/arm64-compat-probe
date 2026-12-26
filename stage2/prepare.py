"""Patch only this diagnostic build, never the original game runtime."""
from pathlib import Path
import shutil
import sys

src = Path(sys.argv[1]).resolve()
shutil.copyfile(src / "probe.cpp", "host/sdl/pe_probe.cpp")

def replace_once(path, before, after):
    p = Path(path)
    s = p.read_text()
    assert s.count(before) == 1, f"upstream source changed: {p}"
    p.write_text(s.replace(before, after))

replace_once("host/CMakeLists.txt", "  pop_link_sdl(recomp_app)\n",
             "  target_sources(recomp_app PRIVATE ${HOST}/sdl/pe_probe.cpp)\n  pop_link_sdl(recomp_app)\n")
replace_once("host/sdl/main.cpp",
    '    g_gpu = gpu::create_default_device();\n    if (!g_gpu) {\n        fprintf(stderr, RECOMP_APP_NAME ": no GPU device is available',
    '    g_gpu = gpu::create_default_device();\n    extern void pe_probe_show(gpu::Device *);\n'
    '    pe_probe_show(g_gpu.get());\n    return 0; // fixture ends here, no launcher.\n'
    '    if (!g_gpu) {\n        fprintf(stderr, RECOMP_APP_NAME ": no GPU device is available')
# The fixture has no icon resource; avoid an irrelevant extraction error.
p = Path("cmake/IosBundle.cmake")
s = p.read_text()
start = s.index("    # The app icon is the game's own:")
end = s.index("  endif()", start)
p.write_text(s[:start] + s[end:])
# Explicitly allow an unsigned diagnostic build, which is re-signed by SideStore.
replace_once("CMakeLists.txt",
    '  if(RECOMP_IOS_TEAM STREQUAL "" AND NOT POP_TRANSLATE STREQUAL "STUB")',
    '  option(PE_PROBE_UNSIGNED "Build this unsigned diagnostic for later signing" OFF)\n'
    '  if(RECOMP_IOS_TEAM STREQUAL "" AND NOT POP_TRANSLATE STREQUAL "STUB" AND NOT PE_PROBE_UNSIGNED)')
replace_once("host/Info-ios.plist.in",
    '<key>CFBundleShortVersionString</key><string>0.1</string>\n    <key>CFBundleVersion</key><string>1</string>',
    '<key>CFBundleShortVersionString</key><string>0.2</string>\n    <key>CFBundleVersion</key><string>2</string>')
