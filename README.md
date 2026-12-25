# ARM64 iPad compatibility probe

A game-independent diagnostic for a Windows-to-iPadOS compatibility runtime. It uses the pinned MIT-licensed recomp-kit upstream runtime and an original synthetic x86 routine. It neither contains nor requires any commercial game executable, artwork, levels, audio or credentials.

## Build

Open [Actions](https://github.com/andr-line/arm64-compat-probe/actions/workflows/ios-probe.yml) and select **Run workflow**. Changes to the workflow on main also trigger a build. The runner verifies that the resulting executable targets iOS devices and contains ARM64 code. The artifact includes the unsigned IPA (if the build succeeds), build info and diagnostics.

## Test on the iPad

Download the artifact from the successful run, extract its ZIP, and import ARM64Probe.ipa into your existing sideloading app (e.g. SideStore). Sign it with your existing setup. Launch normally **without enabling JIT**.

The app reports four checks:

- Static x86 → ARM64: 256 deterministic arithmetic/branch inputs with stack and return checks.
- Metal device initialization.
- Direct3D 9 renderer clear and pixel readback.
- Direct3D 9 shader translation, draw and pixel readback.

Screenshot the results before dismissing the dialog. The normal upstream stub launcher may appear afterward; there is no game to import.

This is not a playable game or a performance benchmark. The graphics checks exercise the host renderer, not the entire guest D3D9 API. No game compatibility, controller support, media decoding or frame-rate claim follows from these tests.

## Upstream

[recomp-kit](https://github.com/veritr1x/recomp-kit), pinned to `4a7da07447e59f02491484c17e4b35543f50f3dd`. Upstream license/notice files are included in the built app.
