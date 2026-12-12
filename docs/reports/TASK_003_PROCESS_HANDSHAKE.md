# Task 003 — Isolated game process and JSON Lines handshake

Test target: macOS ARM64, CMake + Ninja, vcpkg Manifest Mode, engine baseline v0.3.1 / `c2dfd82`. At Task 003 completion, the AI subprocess started only with `-ai-env` and supported `hello` and `close`. [Task 004](TASK_004_RESET_OBSERVE.md) extends that implementation with restricted reset/observe.

## Implementation

| Files | Change |
|---|---|
| [src/main.cpp](../../src/main.cpp), [src/Lawn/AIProcess.h](../../src/Lawn/AIProcess.h), [src/Lawn/AIProcess.cpp](../../src/Lawn/AIProcess.cpp) | Route the explicit AI option to a main-thread protocol loop. Validate absolute resource and save roots, claim a new private temporary save directory, parse bounded UTF-8 JSON Lines and respond immediately. A dedicated descriptor retains protocol stdout while ordinary stdout goes to stderr. A short poll interval keeps SDL events responsive while waiting on stdin without introducing a blocking input thread. |
| [src/LawnApp.cpp](../../src/LawnApp.cpp), [src/LawnApp.h](../../src/LawnApp.h) | Create a fresh in-memory AI player through the profile manager. Run normal resource initialization and complete loading before returning Ready. Keep SDL drawing and window events available while idle. The handshake does not create a Board or run gameplay ticks. |
| [SexyAppBase.cpp](../../src/SexyAppFramework/SexyAppBase.cpp), [SexyAppBase.h](../../src/SexyAppFramework/SexyAppBase.h), [default Input.cpp](../../src/SexyAppFramework/platform/default/Input.cpp) | Install the isolated data root before initialization I/O. Skip SDL's default preference-directory lookup for AI mode. Route startup errors to stderr and the pending handshake, preserve window events and quit, and suppress human gameplay input for AI sessions. The mode flag defaults to off. |
| [CMakeLists.txt](../../CMakeLists.txt), [CMake/ProjectVersion.h.in](../../CMake/ProjectVersion.h.in), [vcpkg.json](../../vcpkg.json) | Enable this process path for Darwin vcpkg builds. Reuse the generated engine version and Git description. Add the macOS-scoped `nlohmann-json` manifest port because the project had no JSON parser for nested, UTF-8 protocol frames. Reject duplicate keys during parsing. |
| [scripts/ai/smoke_handshake.py](../../scripts/ai/smoke_handshake.py) | Start the real executable with private temporary saves and three pipes. Drain stderr concurrently, check response envelopes, detect any extra stdout, assert the exit code, and reap the process before removing its session directory. |
| [Environment spec](../ai/ENVIRONMENT_SPEC.md), [Protocol spec](../ai/PROTOCOL_SPEC.md), [Task 002 design](TASK_002_INTERFACE_DESIGN.md) | Align later gameplay tests with first-time Adventure 1-1, the original tutorial, 150 initial sun, and a 100-sun Peashooter. The handshake smoke test stops before gameplay. |

## Run

From the repository root, using the configured `build-mac/` directory and a macOS session with SDL display access:

```sh
cmake -B build-mac
cmake --build build-mac --parallel 8
python3 scripts/ai/smoke_handshake.py build-mac/pvz-portable assets --checks
python3 scripts/ai/smoke_handshake.py build-mac/pvz-portable assets
```

The first launch can spend time compiling animation and particle definitions. These caches and registry data belong in the session's save tree. The script's launcher owns and removes that tree. A direct launcher must provide an empty, owner-only (0700) directory beneath an OS temporary root, distinct from the resource tree. Close sends its final response before cleanup, so a controller should also wait for the process exit status.

## AI process and build verification

| Check | Result |
|---|---|
| Existing macOS ARM64 vcpkg/Ninja build | Passed. The JSON port resolved through the configured vcpkg registry and the executable built successfully. |
| Two real `hello → close` runs | Passed with exit code 0 and no extra stdout. The startup response reported engine 0.3.1, a Git-derived build description, Ready state, and empty mode and capability lists. The Python launcher removed each session directory. Close was verified with stdin held open until the child exited. |
| Protocol failures and EOF | Passed for malformed JSON, duplicate keys, version mismatch, close before hello, unsupported commands and oversize framing. Dropping stdin after a successful handshake exited 0 without extra output. |
| Invalid resource and save inputs | Passed for missing resource or save directories, overlapping paths, symlink save targets, and a temporary invalid resource archive. Startup responded with fatal `STARTUP_FAILED` and exited 1. |
| Main-menu delayed resource failure | Passed with two temporary resource copies. Removing an image from each of `DelayLoad_Zombatar` and `DelayLoad_Almanac` caused fatal `STARTUP_FAILED`, exit code 1, and no extra stdout. The game selector is created only after both groups load, and the healthy AI handshake still reaches Ready. |
| Profile and resource integrity | The existing player data and game resources had the same file lists and SHA-256 contents before and after the tests. No personal profile or resource was staged. |
| AI window-close interaction | Pending manual verification. The SDL quit/window-close code shares normal process cleanup. The exercised shutdown paths were protocol close and stdin EOF. |

The initial attempt to launch from the sandbox could not access a display. It returned a structured startup failure. Successful runtime tests used the macOS graphical session with the same executable and temporary paths.

## Normal desktop regression

The player-name prompt came from the ordinary `build-mac/pvz-portable -resdir=<assets> -savedir=<fresh-test-directory>` launch. The temporary test directory was empty. The AI process uses the same executable with the explicit `-ai-env` option and creates `AI Session` internally before reaching Ready. Its handshake needs no human input.

| Check | Result |
|---|---|
| Normal startup | Started without the AI option against a separate fresh temporary save directory. Logs confirmed resource loading and entry to the game selector; the process exited normally. |
| Adventure 1-1 desktop regression | User-reported manual verification after the Task 003 implementation and `888b292` resource-loading fix: the user completed normal-mode Adventure 1-1 and reported no abnormalities. This is a manual result, separate from automated AI handshake tests; no independent per-action HUD measurements were reported. |
| Other manual regression coverage | Still pending: targeted pause/resume, minimization/restoration, save/continue, further Adventure progression and survival repick. The completed 1-1 playthrough does not establish coverage for these cases. |

For remaining desktop checks, launch without `-ai-env` using a disposable test save directory. This report does not infer which profile name was used in the completed manual playthrough.

## Scope and remaining work

At Task 003 completion, `hello` and `close` were the only supported commands. Restricted `reset` and `observe` are implemented in Task 004. `get_legal_actions`, `step`, planting and sun collection, seed control, Checkpoint Pool and headless execution remain unimplemented. The current startup loads resources synchronously on the game thread during the initial hello. The idle loop pumps window events after startup without an input thread. Further work should measure startup responsiveness before changing loading or simulation scheduling.
