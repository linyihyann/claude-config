# PR checklist

Run every item before opening a merge request into `LoRa_Security`. Each one mirrors a job in `.gitlab-ci.yml`, so a local failure is the pipeline failure you would otherwise see after the push. How to report the results is in `D:\claude-config\rules\auto-commit-push-mr.md` ("PR 的時機").

## 檢查表

`open_mr.py` 只讀這張表。各項的完整指令、完成條件與原因在下面的編號說明。

| 檢查 | 指令 | 什麼時候跑 |
|---|---|---|
| 1 Commit messages | `python tools/ci/lint_commit_msg.py --range origin/AB_Bank..HEAD` | 每個 MR |
| 2 Copies stay untouched | `git diff --name-only origin/LoRa_Security...HEAD -- tools/test/engine` | 改路徑 `tools/test/engine/`、`tools/ci/check_requirements.py`、`tools/ci/check_toolchain.py`、`tools/ci/crap.py`、`tools/ci/gitlab_junit.py`、`tools/ci/toolchain.json`、`tools/ci/changelog_section.py`、`tools/ci/fw_version.py`、`tools/ci/lint_commit_msg.py`、`tools/ci/hooks/commit-msg`、`V3_nonTrustZone/cmake/stm32_firmware.cmake`、`V3_nonTrustZone/cmake/stm32cubeide-gcc.cmake` |
| 3 New top-level entries | `git diff --name-only origin/LoRa_Security...HEAD \| cut -d/ -f1 \| sort -u` | 改路徑 `*` |
| 4 Host tests | `ctest --preset host-test` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 4 Host tests | `python ../ci/check_requirements.py` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 5 CRAP | `python ../ci/crap.py` | 改路徑 `*.c` |
| 6 Mutant catalog | `python engine/mutate.py --coverage` | 改路徑 `*.c`、`*.h`、`tools/test/` |
| 7 Image packer | `python -m unittest discover -s tools -p "test_image_pack.py"` | 改路徑 `tools/image_pack.py`、`tools/test_image_pack.py`、`tools/keys/` |
| 8 Headers | `python D:/claude-config/skills/coding-rules/tools/check_headers.py` | 改路徑 `*.h` |

## 說明

1. **Commit messages** (`commit-msg:lint`): `python tools/ci/lint_commit_msg.py --range origin/AB_Bank..HEAD`. The job's `COMMIT_LINT_BASE` in `.gitlab-ci.yml` is `AB_Bank`, so the range starts there, not at `origin/LoRa_Security`. Done when it exits 0.
2. **Copies stay untouched** (`toolkit:host-test`, `toolkit:cmake`, `toolkit:drift`): these paths are copies of ci-common `toolkit/`, compared by sha256. Run `git diff --name-only origin/LoRa_Security...HEAD -- tools/test/engine tools/ci/check_requirements.py tools/ci/check_toolchain.py tools/ci/crap.py tools/ci/gitlab_junit.py tools/ci/toolchain.json tools/ci/changelog_section.py tools/ci/fw_version.py tools/ci/lint_commit_msg.py tools/ci/hooks/commit-msg V3_nonTrustZone/cmake/stm32_firmware.cmake V3_nonTrustZone/cmake/stm32cubeide-gcc.cmake`. Done when it prints nothing; a changed copy goes to ci-common first and returns as a whole-file copy.
3. **New top-level entries** (`.rules:skip-docs-only`): `git diff --name-only origin/LoRa_Security...HEAD | cut -d/ -f1 | sort -u`. Done when every name is either listed under `changes:` in `.gitlab-ci.yml` or a docs-only path; a missing one is added to that list in the same MR, otherwise its merge builds nothing.
4. **Host tests** (`test:host`), from `tools/test` with `C:\MinGW\bin` on PATH: `cmake --preset host-test`, `cmake --build --preset host-test`, `ctest --preset host-test --output-junit host-test-junit.xml`, then `python ../ci/check_requirements.py out/host-test-junit.xml` (ctest writes the file under `tools/test/out/`). The CI job runs the script after ctest; it fails a test whose `REQUIREMENT` text does not start with `§`. Run when `.c`, `.h`, or `tools/test/` changed. Done when ctest ends with `100% tests passed` and the script exits 0 (2026-12-21: 41 new tests without `§` were found only just before the merge request, because this item did not run the script).
5. **CRAP** (`test:crap`), from `tools/test`: `cmake --preset host-test-coverage`, `cmake --build --preset host-test-coverage`, `ctest --preset host-test-coverage`, `python ../ci/crap.py`. Run when `.c` changed. Done when `crap.py` exits 0 (no function above 30, baseline unchanged).
6. **Mutant catalog** (last step of `test:host`; the full `test:mutation` runs only on the schedule): from `tools/test`, `python engine/mutate.py --coverage`. Run after item 4 whenever item 4 runs: it reads the test roster from the build folder, so a stale build reports tests the tree no longer has. It also fails when a mutant's `find` no longer matches its `.c` file exactly once, so any edit to a `.c` file a mutant targets needs it, even a whitespace-only one (2026-11-25: converting tabs to spaces in the bootloader's `bank.c` failed that repo's `test:host` here). Done when it exits 0 with `every test is named by at least one mutant`.
7. **Image packer** (no CI job; the bootloader repo does not run it in CI either): from the repo root with openssl on PATH (`/mingw64/bin` in Git Bash), `python -m unittest discover -s tools -p "test_image_pack.py"`. Run when `tools/image_pack.py`, `tools/test_image_pack.py`, or `tools/keys/` changed (issue #7). Done when it ends with `OK` (41 tests on 2026-11-26, about 70 s).
8. **Headers** (no CI job; `fw-review` step 4 runs it): after the commits, from the repository root run `python D:/claude-config/skills/coding-rules/tools/check_headers.py --repo . --base origin/LoRa_Security`. It reads the committed `.h` files. Run when a `.h` changed or was added. Done when no `FAIL` or `CHECK` line names a symbol or comment this merge request added or changed; lines of older code stay, and lines of modules copied from the controller are allowed when an open controller issue tracks them (name it). Report the `check_headers:` summary line.
