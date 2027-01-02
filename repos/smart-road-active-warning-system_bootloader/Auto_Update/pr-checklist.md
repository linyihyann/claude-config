# PR checklist

Run every item before opening a merge request into `Auto_Update`. Each one mirrors a job in `.gitlab-ci.yml`, so a local failure is the pipeline failure you would otherwise see after the push. How to report the results is in `D:\claude-config\rules\auto-commit-push-mr.md` ("PR 的時機").

Run from the repo root unless the item says otherwise. Items 4-6 need `HOSTCC` set (D182: `C:\MinGW\bin\gcc.exe`) and that folder on PATH (`tools/test/README.md`).

## 檢查表

`open_mr.py` 只讀這張表。各項的完整指令、完成條件與原因在下面的編號說明。

| 檢查 | 指令 | 什麼時候跑 |
|---|---|---|
| 1 Commit messages | `python tools/ci/lint_commit_msg.py --range origin/AB_Bank..HEAD` | 每個 MR |
| 2 Copies stay untouched | `git diff --name-only origin/Auto_Update...HEAD -- tools/test/engine` | 改路徑 `tools/test/engine/`、`tools/ci/check_requirements.py`、`tools/ci/check_toolchain.py`、`tools/ci/crap.py`、`tools/ci/gitlab_junit.py`、`tools/ci/toolchain.json`、`tools/ci/changelog_section.py`、`tools/ci/fw_version.py`、`tools/ci/lint_commit_msg.py`、`tools/ci/hooks/commit-msg`、`V3_nonTrustZone_changegroup/cmake/stm32_firmware.cmake`、`V3_nonTrustZone_changegroup/cmake/stm32cubeide-gcc.cmake` |
| 3 Host toolchain | `python tools/ci/check_toolchain.py` | 改路徑 `*` |
| 4 Host tests | `ctest --preset host-test` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 5 CRAP | `python ../ci/crap.py` | 改路徑 `*.c` |
| 6 Mutant catalog | `python engine/mutate.py --coverage` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 7 Firmware builds | `cmake --build --preset Debug` | 改路徑 `V3_nonTrustZone_changegroup/` |
| 7 Firmware builds | `cmake --build --preset BASE` | 改路徑 `V3_nonTrustZone_changegroup/` |
| 8 Copies in other repos | `Copies in other repos` | 改路徑 `V3_nonTrustZone_changegroup/` |
| 10 Changed lines | `python tools/ci/check_changes.py branch` | 改 `.c`／`.h` |
| 11 Stack usage | `python tools/ci/check_stack_usage.py` | 改路徑 `V3_nonTrustZone_changegroup/` |

## 說明

1. **Commit messages** (`commit-msg:lint`): `python tools/ci/lint_commit_msg.py --range origin/AB_Bank..HEAD`. Done when it exits 0.
2. **Copies stay untouched** (`toolkit:drift`, `toolkit:host-test`, `toolkit:cmake`): these paths are copies of ci-common `toolkit/`, compared by sha256. Run `git diff --name-only origin/Auto_Update...HEAD -- tools/test/engine tools/ci/check_requirements.py tools/ci/check_toolchain.py tools/ci/crap.py tools/ci/gitlab_junit.py tools/ci/toolchain.json tools/ci/changelog_section.py tools/ci/fw_version.py tools/ci/lint_commit_msg.py tools/ci/hooks/commit-msg V3_nonTrustZone_changegroup/cmake/stm32_firmware.cmake V3_nonTrustZone_changegroup/cmake/stm32cubeide-gcc.cmake`. Done when it prints nothing; a changed copy goes to ci-common first and returns as a whole-file copy.
3. **Host toolchain** (`toolchain:host-test`): `python tools/ci/check_toolchain.py`. Done when it exits 0 (host gcc, lizard and ruby match `tools/ci/toolchain.json`).
4. **Host tests** (`test:host`), from `tools/test`: `cmake --preset host-test`, `cmake --build --preset host-test`, `ctest --preset host-test`. Run when `.c`, `.h`, or `tools/test/` changed. Done when ctest ends with `100% tests passed`.
5. **CRAP** (`test:crap`), from `tools/test`: `cmake --preset host-test-coverage`, `cmake --build --preset host-test-coverage`, `ctest --preset host-test-coverage`, `python ../ci/crap.py`. Run when `.c` changed. Done when `crap.py` exits 0 (no function above 30, baseline unchanged).
6. **Mutant catalog** (last step of `test:host`; the full `test:mutation` runs only on the schedule): from `tools/test`, `python engine/mutate.py --coverage`. Run after item 4 whenever item 4 runs: it reads the test roster from the build folder, so a stale build reports tests the tree no longer has. It also fails when a mutant's `find` no longer matches its `.c` file exactly once, so any edit to a `.c` file a mutant targets needs it, even a whitespace-only one (2026-11-25: converting tabs to spaces in `bank.c` failed `test:host` here). Done when it exits 0 with `every test is named by at least one mutant`.
7. **Firmware builds** (`build:debug`, `build:base`), from `V3_nonTrustZone_changegroup`: `cmake --preset Debug`, `cmake --build --preset Debug`, then the same with `BASE`. Run when anything under `V3_nonTrustZone_changegroup/` changed. Done when both builds finish and print the `size` line. Debug is the controller image (`SRAWS_BL_Ctrl`), BASE is the BASE MCU image (`SRAWS_BL_BS`); a macro that only one of them compiles is checked only by its own build.
8. **Copies in other repos**: `V3_nonTrustZone_changegroup/Core/Src/bank.c` and `Core/Inc/bank.h` are kept byte-for-byte in the basestation and controller repos (`V3_nonTrustZone/Core/Src/bank.c`, `Core/Inc/bank.h`), and basestation holds a BASE build of the bootloader as `V3_nonTrustZone/Combine/SRAWS_BL_BS.bin`. Run when `bank.c` or `bank.h` changed, or any file the BASE build compiles. Done when the MR description lists each repo that still needs the copy (its commit message says `（複製 <bootloader commit>）`) or says why none does; the copy goes in its own MR in that repo, not in this one.

9. **Mutants** (`test:mutation`, scheduled only): not run before opening a merge request, not even `mutate.py --filter` or `--changed` on the changed files (decided 2026-11-26; applies to every project, 2026-12-22). This branch has no mutation schedule (bootloader has only schedule 6 on `AB_Bank`, 2026-12-22), so mutants get no verdict on `Auto_Update` until one is added. Report this item as `未跑：只由排程跑（本分支沒有排程）`. When a test was added or changed, `fw-mutant-writer` updates the `kills` of the existing mutants on that `.c` from the spec (2026-11-27 four `COLLATERAL` in pipelines 1589 and 1592 came from missing `kills`); a `find` that no longer matches is caught by `--coverage` in item 6.

10. **Changed lines** (`changed-lines:check`): `python tools/ci/check_changes.py branch`, after committing. It compares with the common ancestor of `origin/<target_branch>` in `.coding-rules.json` and needs cppcheck (`git config codingrules.cppcheck`). Done when it exits 0.

11. **Stack usage** (`test:stack-usage`): from the repo root, `python tools/ci/check_stack_usage.py`, after the Debug build of item 7. Done when it exits 0. A merge can raise the deepest call chain with no conflict (2027-01-02, merging `LoRa_Security`: 1680 → 1712 bytes, over `_Min_Stack_Size`).

Items 1-7 were run on 2026-11-25 against `origin/AB_Bank` at `fc820f2`: lint 0 commits, toolchain exit 0, 220 of 220 tests passed, CRAP 197 functions none above 30, `mutate.py --coverage` every test named by a mutant, Debug and BASE both built.
