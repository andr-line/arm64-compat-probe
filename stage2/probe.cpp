// End-to-end fixture. The PE and all of its pixels are original test material.
#include "../d3d_render.h"
#include "../gpu/gpu_factory.h"
#include "../../dx/dx.h"
#include "../../dx/host_d9.h"
#include "../../runtime/layout.h"
#include "../../runtime/loader.h"
#include "../../runtime/memory.h"
#include "../../runtime/x86.h"
#include <SDL3/SDL.h>
#include <cstdio>
#include <cstring>

void pe_probe_show(gpu::Device *device) {
    const bool metal = device && std::strcmp(gpu::default_backend_name(), "metal") == 0;
    const std::string exe = host_resource("game/PEPROBE.EXE");
    const bool loaded = !exe.empty() && loader_load(exe.c_str());
    unsigned imports = loaded ? loader_iat_patched() : 0;
    unsigned stage = 0, status = 0, result = 0xffffffffu;
    bool gpu = false, stack_ok = false;
    if (loaded) {
        dx_register_shims();
        loader_init_context(loader_context());
        X86 *c = loader_context();
        const uint32_t initial_sp = c->r[R_ESP];
        gpu = metal && host_d9_use_device_for_test(device) && host_d9_active();
        if (imports == 2 && gpu) {
            run_entry(c);
            stage = rd32(0x00402000u);
            status = rd32(0x00402004u);
            result = c->r[R_EAX];
            stack_ok = c->r[R_ESP] == initial_sp + 4u;
        }
    }
    const bool passed = loaded && imports == 2 && gpu && stage == 6 && !result && stack_ok;
    char report[750];
    std::snprintf(report, sizeof report,
        "PE32 load + SHA-256: %s\n"
        "Import slots patched: %u/2\n"
        "Metal-backed D3D9: %s\n"
        "Win32 import call: %s\n"
        "D3D9 factory + vtable: %s\n"
        "D3D9 CreateDevice: %s\n"
        "Clear/guest pixel read: %s\n"
        "Triangle/guest pixel read: %s\n"
        "COM release + return: %s\n"
        "x86 stack balanced: %s\n"
        "Last stage %u/6; status 0x%08x; exit 0x%08x\n%s\n"
        "Original diagnostic only; no game files.",
        loaded ? "PASS" : "FAIL", imports, gpu ? "PASS" : "FAIL",
        stage >= 1 ? "PASS" : "FAIL", stage >= 2 ? "PASS" : "FAIL",
        stage >= 3 ? "PASS" : "FAIL", stage >= 4 ? "PASS" : "FAIL",
        stage >= 5 ? "PASS" : "FAIL", stage >= 6 && !result ? "PASS" : "FAIL",
        stack_ok ? "PASS" : "FAIL", stage, status, result, loaded ? "" : loader_error());
    SDL_Log("%s", report);
    SDL_ShowSimpleMessageBox(passed ? SDL_MESSAGEBOX_INFORMATION : SDL_MESSAGEBOX_WARNING,
                             "ARM64 PE compatibility probe", report, nullptr);
    if (gpu)
        host_d9_use_device_for_test(nullptr);
}
