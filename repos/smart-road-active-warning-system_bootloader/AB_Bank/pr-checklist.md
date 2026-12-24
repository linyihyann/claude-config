# PR checklist

Run every item before opening a merge request into `AB_Bank`. Each one mirrors a job in `.gitlab-ci.yml`, so a local failure is the pipeline failure you would otherwise see after the push. How to report the results is in `D:\claude-config\rules\auto-commit-push-mr.md` ("PR 的時機").

Run from the repo root unless the item says otherwise. Items 4-6 need `HOSTCC` set (D182: `C:\MinGW\bin\gcc.exe`) and that folder on PATH (`tools/test/README.md`).

## 檢查表

`open_mr.py` 只讀這張表。各項的完整指令、完成條件與原因在下面的編號說明。

| 檢查 | 指令 | 什麼時候跑 |
|---|---|---|
| 1 Commit messages | `python tools/ci/lint_commit_msg.py --range origin/AB_Bank..HEAD` | 每個 MR |
| 2 Copies stay untouched | `git diff --name-only origin/AB_Bank...HEAD -- tools/test/engine` | 改路徑 `tools/test/engine/`、`tools/ci/check_requirements.py`、`tools/ci/check_toolchain.py`、`tools/ci/crap.py`、`tools/ci/gitlab_junit.py`、`tools/ci/toolchain.json`、`tools/ci/changelog_section.py`、`tools/ci/fw_version.py`、`tools/ci/lint_commit_msg.py`、`tools/ci/hooks/commit-msg`、`V3_nonTrustZone_changegroup/cmake/stm32_firmware.cmake`、`V3_nonTrustZone_changegroup/cmake/stm32cubeide-gcc.cmake` |
| 3 Host toolchain | `python tools/ci/check_toolchain.py` | 改路徑 `*` |
| 4 Host tests | `ctest --preset host-test` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 5 CRAP | `python ../ci/crap.py` | 改路徑 `*.c` |
| 6 Mutant catalog | `python engine/mutate.py --coverage` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 7 Firmware builds | `cmake --build --preset Debug` | 改路徑 `V3_nonTrustZone_changegroup/` |
| 7 Firmware builds | `cmake --build --preset BASE` | 改路徑 `V3_nonTrustZone_changegroup/` |
| 8 Copies in other repos | `Copies in other repos` | 改路徑 `V3_nonTrustZone_changegroup/` |
| 10 Data shared with interrupts | `python tools/check_shared_data.py` | 改路徑 `*.c`、`*.h`、`tools/check_shared_data.py` |
| 10 Data shared with interrupts | `python -m unittest discover -s tools -p "test_check_shared_data.py"` | 改路徑 `tools/check_shared_data.py`、`tools/test_check_shared_data.py` |

## 說明

1. **Commit messages** (`commit-msg:lint`): `python tools/ci/lint_commit_msg.py --range origin/AB_Bank..HEAD`. Done when it exits 0.
2. **Copies stay untouched** (`toolkit:drift`, `toolkit:host-test`, `toolkit:cmake`): these paths are copies of ci-common `toolkit/`, compared by sha256. Run `git diff --name-only origin/AB_Bank...HEAD -- tools/test/engine tools/ci/check_requirements.py tools/ci/check_toolchain.py tools/ci/crap.py tools/ci/gitlab_junit.py tools/ci/toolchain.json tools/ci/changelog_section.py tools/ci/fw_version.py tools/ci/lint_commit_msg.py tools/ci/hooks/commit-msg V3_nonTrustZone_changegroup/cmake/stm32_firmware.cmake V3_nonTrustZone_changegroup/cmake/stm32cubeide-gcc.cmake`. Done when it prints nothing; a changed copy goes to ci-common first and returns as a whole-file copy.
3. **Host toolchain** (`toolchain:host-test`): `python tools/ci/check_toolchain.py`. Done when it exits 0 (host gcc, lizard and ruby match `tools/ci/toolchain.json`).
4. **Host tests** (`test:host`), from `tools/test`: `cmake --preset host-test`, `cmake --build --preset host-test`, `ctest --preset host-test`. Run when `.c`, `.h`, or `tools/test/` changed. Done when ctest ends with `100% tests passed`.
5. **CRAP** (`test:crap`), from `tools/test`: `cmake --preset host-test-coverage`, `cmake --build --preset host-test-coverage`, `ctest --preset host-test-coverage`, `python ../ci/crap.py`. Run when `.c` changed. Done when `crap.py` exits 0 (no function above 30, baseline unchanged).
6. **Mutant catalog** (last step of `test:host`; the full `test:mutation` runs only on the schedule): from `tools/test`, `python engine/mutate.py --coverage`. Run after item 4 whenever item 4 runs: it reads the test roster from the build folder, so a stale build reports tests the tree no longer has. It also fails when a mutant's `find` no longer matches its `.c` file exactly once, so any edit to a `.c` file a mutant targets needs it, even a whitespace-only one (2026-11-25: converting tabs to spaces in `bank.c` failed `test:host` here). Done when it exits 0 with `every test is named by at least one mutant`.
7. **Firmware builds** (`build:debug`, `build:base`), from `V3_nonTrustZone_changegroup`: `cmake --preset Debug`, `cmake --build --preset Debug`, then the same with `BASE`. Run when anything under `V3_nonTrustZone_changegroup/` changed. Done when both builds finish and print the `size` line. Debug is the controller image (`SRAWS_BL_Ctrl`), BASE is the BASE MCU image (`SRAWS_BL_BS`); a macro that only one of them compiles is checked only by its own build.
8. **Copies in other repos**: `V3_nonTrustZone_changegroup/Core/Src/bank.c` and `Core/Inc/bank.h` are kept byte-for-byte in the basestation and controller repos (`V3_nonTrustZone/Core/Src/bank.c`, `Core/Inc/bank.h`), and basestation holds a BASE build of the bootloader as `V3_nonTrustZone/Combine/SRAWS_BL_BS.bin`. Run when `bank.c` or `bank.h` changed, or any file the BASE build compiles. Done when the MR description lists each repo that still needs the copy (its commit message says `（複製 <bootloader commit>）`) or says why none does; the copy goes in its own MR in that repo, not in this one.

9. **Mutants** (`test:mutation`, scheduled only): not run before opening a merge request, not even `mutate.py --filter` or `--changed` on the changed files (decided 2026-11-26: mutation stays out of development time; here 277 `lora-`/`link-`/`msg-` mutants were estimated at more than 20 h on 2026-12-22). The result comes only from the scheduled pipeline (schedule 6, `AB_Bank`). Report this item as `未跑：只由排程跑`. When a test was added or changed, `fw-mutant-writer` updates the `kills` of the existing mutants on that `.c` from the spec (2026-11-27 four `COLLATERAL` in pipelines 1589 and 1592 came from missing `kills`); a `find` that no longer matches is caught by `--coverage` in item 6. Wrong `kills` or surviving mutants show up in the next scheduled run and are fixed in a follow-up merge request.

10. **Data shared with interrupts** (no CI job; bootloader #51): `python tools/check_shared_data.py`. Run when the script exists on the branch and `.c`, `.h`, the script or the table in `V3_nonTrustZone_changegroup/docs/AB_bank更新.md` §6.2.1 changed. Done when it exits 0 with `OK: all <n> variables the interrupt functions touch are listed` and prints no `WARN` line. `FAIL <variable> (<function>)` means an interrupt function touches a variable the table lacks: add it to the table with who writes it, who reads it and why that is safe. `WARN <name>` means a listed name is no longer touched: remove the row. It does not see pointers, function pointers, assembly, macros, or functions outside `Core/` and `stm32u3xx_hal.c`. When the script itself changed, also run `python -m unittest discover -s tools -p "test_check_shared_data.py"`.

Items 1-7 were run on 2026-11-25 against `origin/AB_Bank` at `fc820f2`: lint 0 commits, toolchain exit 0, 220 of 220 tests passed, CRAP 197 functions none above 30, `mutate.py --coverage` every test named by a mutant, Debug and BASE both built.
