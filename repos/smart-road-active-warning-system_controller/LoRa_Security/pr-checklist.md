# PR checklist

Run every item before opening a merge request into `LoRa_Security`. Items 1–5 each mirror a job in the merge request pipeline in `.gitlab-ci.yml`, so a local failure is the pipeline failure you would otherwise see after the push. Item 6 is scheduled only and is not run here. How to report the results is in `D:\claude-config\rules\auto-commit-push-mr.md` ("PR 的時機").

The host-test jobs read the same `.gitlab-ci.yml` and `tools/ci/project.json` as `LoRa_Collision`; the commands below are the ones of that branch's checklist, with the base branch changed where a command names it.

## 檢查表

`open_mr.py` 只讀這張表。各項的完整指令、完成條件與原因在下面的編號說明。

| 檢查 | 指令 | 什麼時候跑 |
|---|---|---|
| 1 Commit messages | `python tools/ci/lint_commit_msg.py --range origin/LoRa_Collision..HEAD` | 每個 MR |
| 2 Copies stay untouched | `git diff --name-only origin/LoRa_Security...HEAD -- tools/test/engine` | 改路徑 `tools/test/engine/`、`tools/ci/check_requirements.py`、`tools/ci/check_toolchain.py`、`tools/ci/crap.py`、`tools/ci/gitlab_junit.py`、`tools/ci/toolchain.json`、`tools/ci/changelog_section.py`、`tools/ci/fw_version.py`、`tools/ci/lint_commit_msg.py`、`tools/ci/hooks/commit-msg`、`V3_nonTrustZone/cmake/stm32_firmware.cmake`、`V3_nonTrustZone/cmake/stm32cubeide-gcc.cmake` |
| 3 Host tests | `ctest --preset host-test` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 3 Host tests | `python ../ci/check_requirements.py` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 3 Host tests | `python engine/mutate.py --coverage` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 4 CRAP | `python ../ci/crap.py` | 改路徑 `*.c` |
| 5 Firmware build | `cmake --build --preset Debug` | 改路徑 `*.c`、`*.h` |
| 7 Headers | `python D:/claude-config/skills/coding-rules/tools/check_headers.py` | 改路徑 `*.h` |

## 說明

1. **Commit messages** (`commit-msg:lint`): `python tools/ci/lint_commit_msg.py --range origin/LoRa_Collision..HEAD`. The job's `COMMIT_LINT_BASE` in `.gitlab-ci.yml` is `LoRa_Collision`, so the range starts there, not at `origin/LoRa_Security`. Done when it exits 0.
2. **Copies stay untouched** (`toolkit:host-test`, `toolkit:cmake`, `toolkit:drift`): these paths are copies of ci-common `toolkit/`, compared by sha256. Run `git diff --name-only origin/LoRa_Security...HEAD -- tools/test/engine tools/ci/check_requirements.py tools/ci/check_toolchain.py tools/ci/crap.py tools/ci/gitlab_junit.py tools/ci/toolchain.json tools/ci/changelog_section.py tools/ci/fw_version.py tools/ci/lint_commit_msg.py tools/ci/hooks/commit-msg V3_nonTrustZone/cmake/stm32_firmware.cmake V3_nonTrustZone/cmake/stm32cubeide-gcc.cmake`. Done when it prints nothing; a changed copy goes to ci-common first and returns as a whole-file copy. After ci-common's checksum table changes, a job of an old pipeline still uses the old table and cannot be retried: create a new pipeline.
3. **Host tests** (`test:host`), from `tools/test` with `C:\MinGW\bin` on PATH and `HOSTCC=C:/MinGW/bin/gcc.exe`: `cmake --preset host-test`, `cmake --build --preset host-test`, `ctest --preset host-test --output-junit host-test-junit.xml`, then `python ../ci/check_requirements.py out/host-test-junit.xml` (ctest writes the file under `tools/test/out/`, so from `tools/test` the path is `out/host-test-junit.xml`; `out/out/` does not exist) and `python engine/mutate.py --coverage` (the job template `.stm32cubeide-cmake:host-test` in ci-common runs both after ctest; `--coverage` fails when any test is not named by a mutant's `kills`, so a new test needs a mutant entry in `tools/test/mutants/` before the merge request, and it takes seconds, unlike the full mutation run in item 6). Run when `.c`, `.h`, or `tools/test/` changed. Done when ctest ends with `100% tests passed` and both scripts exit 0. The CI limit per test is `slowest_normal_test.<preset>.seconds` in `tools/ci/project.json` × 1.25 + 4 s (host-test 7.059 s → 12.824 s; host-test-coverage 7.313 s → 13.141 s), and it does not change with the number of tests; report the slowest test's time, and if it exceeds the `seconds` value, re-measure the baseline (ci-common `test-tools-evaluation.md` 〈8〉).
4. **CRAP** (`test:crap`), from `tools/test`: `cmake --preset host-test-coverage`, `cmake --build --preset host-test-coverage`, `ctest --preset host-test-coverage`, `python ../ci/crap.py`. Run when `.c` changed. Done when `crap.py` exits 0 (no function above 30, baseline `tools/ci/crap_baseline.json` unchanged).
5. **Firmware build** (`build:debug`), from `V3_nonTrustZone` with `STM32CUBEIDE_ROOT=C:/ST/STM32CubeIDE_1.18.1/STM32CubeIDE`: `cmake --preset Debug`, `cmake --build --preset Debug`. `Core/Src/mqtt_secret.h` is not in git (the CI job writes it from `MQTT_USER`/`MQTT_PW`); locally a placeholder with `IOT_MQTT_USER` and `IOT_MQTT_PW` defined as strings is enough, and it stays untracked. Run when `.c` or `.h` changed. Done when the build exits 0; report the `size` line of `SRAWS_Ctrl_APP.elf`, and any warning in a function this merge request changed.
6. **Mutants** (`test:mutation`, scheduled only): not run before opening a merge request. The MR pipeline does not run mutation (decided 2026-11-20); the result comes only from the scheduled pipeline (schedule 10), so there is no pipeline failure to catch locally. Report this item as "not run: scheduled only". Do not run `mutate.py --filter`, `--changed`, or the whole roster here (decided 2026-11-26: mutation stays out of development time). A mutant whose `find` no longer matches the changed code is already caught by `--coverage` in item 3; fix that entry in `tools/test/mutants/` until item 3 passes. Wrong `kills` or surviving mutants show up in the next scheduled run and are fixed in a follow-up merge request.

7. **Headers** (no CI job; `fw-review` step 4 runs it): after the commits, from the repository root run `python D:/claude-config/skills/coding-rules/tools/check_headers.py --repo . --base origin/LoRa_Security`. It reads the committed `.h` files, so run it after `git commit`, not before. Run when a `.h` changed or a new public function, type or constant was added. Done when no `FAIL` or `CHECK` line names a symbol or comment this merge request added or changed; the lines of older code stay and are not a failure of this item. Report the `check_headers:` summary line. Reason: controller #155 review round 2 (2026-12-17) found new output structs and a long comment in headers that neither the writers nor this checklist had run the tool against.

`toolchain:versions` and `toolchain:host-test` check the toolchain on the CI runner; they cannot fail because of a change in this repository, so they are not part of the local run.
