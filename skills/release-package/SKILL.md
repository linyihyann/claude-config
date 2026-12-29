---
name: release-package
description: Package a firmware release for an S32DS/S32K project - generate the encrypted .04 image, rename the Combine .srec to the dated [a]app[b]bootloader convention, copy in the test-instruction document, generate the release notes and changelog from the commit history, tag the release, and file it all under docs/Release Version/<app version>, verifying each file against its source. Use whenever the user is releasing, packaging or delivering firmware (發行版本、出貨, including for a named customer), or asks for the .04 image, release notes (發行說明), a changelog, or other release files from a build.
---

# Firmware release packaging

The standard release procedure. It applies to every S32DS/S32K project, so it
lives at user level: change it here once and every project picks it up.

## Which project to release

The user asks for a release as **「發行版本 <客戶>用」**. Each customer is its
own project, and that project's `release.json` already names the test
instructions to ship, so the customer only picks the project directory:

| Customer | Project directory |
|---|---|
| 為昇科 | `D:/01. Project/01. Cubtek_CMC/02. Source Code/S32DS_VS_94G002_1u03` |
| 為升電裝 | `D:/01. Project/02. Hino 500 Heavy/S32DS_VS_94G002_1u03` |

This table is the mapping the user decided (2026-10-15). A customer not listed
here, or 「發行版本」 with no customer: ask which project, rather than guessing
from the working directory or the folder name. Before packaging, check that the
project's `extra_files` is that customer's document from the table under
*Per-project settings*; a mismatch stops the release.

## Procedure

Work through these in order. Steps 1-2 are the ones that actually go wrong.

1. **Build both configurations from the current sources.** `Debug/` and
   `Combine/` are built separately and drift apart constantly — a release made
   from a mismatched pair ships a `.04` and a `.srec` containing *different*
   firmware. Use the VSCode tasks `Build S32 Project (Debug)` and
   `Build S32 Project (Combine)`, or run make directly:

   ```
   cd <project>/Combine && \
     PATH="C:/NXP/S32DS_ARM_v2018.R1/utils/msys32/usr/bin:C:/NXP/S32DS_ARM_v2018.R1/Cross_Tools/gcc-arm-none-eabi-4_9/bin:$PATH" \
     make -j8 all
   ```

   For a delivery the bootloader must be the **production** (encrypted) one:
   run the `🔒 切回量產版` task, or check with
   `tools/flash/bootloader_fsec.ps1 -Mode show`, which must report FSEC `0xFF`.
   Switching it touches the linker script, so Combine must be rebuilt *after*.

2. **Confirm the build landed in the right project.** Several folders here hold
   projects with the same Eclipse name, so an IDE build can easily go to a
   sibling copy. Check the timestamps of `Combine/*.srec` before trusting them.
   If a build fails or writes nothing, see *When a project was copied from
   another machine* below.

3. **Check the scheduled mutation run.** Merge requests do not run mutation
   testing (decided 2026-11-20); only the project's scheduled `test:mutation`
   does, so a release is the last place a missed mutant shows up. Using the
   commands in `references/glab.md` ("排程的 mutation"), find the latest
   scheduled pipeline's `test:mutation` job and check that (a) it ran and
   succeeded, not canceled, and (b) the commit being released is in it:
   `git merge-base --is-ancestor <release commit> <that pipeline's sha>`.
   If it never ran, was canceled, failed, or predates the release commit, say
   so in the reply and ask whether to release anyway. It is a warning, not a
   gate: do not block the release on it.

4. **Dry run:** `release_package.py <project> --check`. Show the user the
   planned folder and filenames.

5. **Package:** the same command without `--check`, then report the
   verification table it prints.

## What a release produces

A folder per release, named for the app version, under
`<project>/docs/Release Version/` — created if absent:

```
docs/Release Version/94.22.185.2b1/
    94.22.185.2b1-V1.0_withchecksum.04
    [260826][a]94.22.185.2b1[b]94.2.1.1r10.srec
    半成品檢測說明_<the project's own>.pdf
    RELEASE_NOTES.md
```

| File | Name | From |
|---|---|---|
| CAN-flash image | `<app_ver>-<ex_info>_withchecksum.04` | `Debug/*.bin` (app only) |
| Combined image | `[YYMMDD][a]<app_ver>[b]<bl_ver>.srec` | `Combine/*.srec` (bootloader + app) |
| Test instructions | as named at the source | `extra_files` in the project's `release.json` (no default) |
| Cyclone image | `[a]<app_ver>[b]<bl_ver>.SAP` | made by hand, see below |
| Release notes | `RELEASE_NOTES.md` | the commit history, see below |

`YYMMDD` is the release date. `[a]` tags the app version, `[b]` the bootloader
version — both read from the images, never typed. The folder name is the app
version, so several releases sit side by side without colliding.

The `.04` is made from the app **`.bin`**, matching the maker tool. Its byte
length is what fixes the payload size, so it is used as-is; when no `.bin` is
present the script rebuilds the same bytes from `Debug/*.srec`.

Every file is read back off disk afterwards and its SHA-256 compared with what
it came from — the `.04` against the bytes just generated, the `.srec` and the
documents against their sources. A mismatch fails the run with exit 5. That
catches a truncated copy, a stale file left in place, or a document swapped
underneath the release, none of which are visible from the file listing.

## Running it

```
python <skill>/scripts/release_package.py <project_dir> --build --check  # build, validate, write nothing
python <skill>/scripts/release_package.py <project_dir> --build          # build and package
python <skill>/scripts/release_package.py <project_dir> --from-04 FILE   # use a GUI-made .04
```

`--build` runs make over both configurations first, which is the whole of steps
1 and 2 above. Prefer it: the commonest failure by far is releasing from a build
that was never made, or made in a sibling copy of the project.

`<project_dir>` is the S32DS project folder — the one containing `Debug/`,
`Combine/` and `docs/`. Always run `--check` first and show the user the planned
filenames before writing anything.

Useful flags:

- `--build` — build Debug and Combine first, then package
- `--date YYMMDD` — override the date stamp (default: today)
- `--overwrite` — replace an existing release folder whose contents differ
- `--from-04 FILE` — take the `.04` from the GUI tool instead of generating it
- `--verify-against FILE` — byte-compare the generated `.04` with a known-good
  one; use this after any change to the packing code, and before overwriting a
  release that has already been delivered — it aborts before writing anything
- `--no-manifest` — skip the `manifest_*.json` release record
- `--no-notes` — skip `RELEASE_NOTES.md` and `CHANGELOG.md`
- `--no-tag` — do not create the `v<app_ver>` tag
- `--notes-from REV` — start the notes range here instead of at the previous tag
- `--force` — package despite failed checks (say clearly what is being overridden)

## The release record

Each release folder gets a `manifest_[a]<app_ver>[b]<bl_ver>.json`, produced by the repo's own
`tools/ci/checks.py manifest` and then augmented. Reusing that script rather
than reimplementing it matters: it is the file the rest of CI trusts to read the
bootloader fields, toolchain version and image segments.

It records the SHA-256 and size of every shipped file, the bootloader `.bin`
identity and headroom, the arm-gcc version, the image segments, and which key
material built the `.04` (`project` or `skill`). Without it a delivered folder
says nothing about how it was made.

Two caveats worth knowing:

- `checks.py` prints the version's 5th byte as a number (`94.22.185.2.65`).
  The release name decodes it (`94.22.185.2b1`). A record carrying both
  spellings invites mistakes, so the decoded form is added as
  `app.version.string` and in the `release` block.
- If the project is not a git repository, `commit`, `tag` and `describe` come
  out `null`. The manifest then identifies the *binaries* but not the sources
  that produced them. Nothing in this skill can fix that.

### Reading a manifest back

`scripts/verify_release.ps1` re-hashes every file in a delivered folder and
compares it against the manifest — use it before handing a folder over, after
copying one anywhere, and whenever a folder has been sitting around:

```powershell
& "$env:USERPROFILE\.claude\skills\release-package\scripts\verify_release.ps1" `
    -Folder "<project>\S32DS_VS_94G002_1u03\docs\Release Version\<app version>"
```

It prints the app/bootloader identity, toolchain, build time and bootloader
headroom, then `OK` per file; exit 1 if any hash or size differs, 2 if no
manifest is present.

To identify a binary that came back from the field, hash it and search the
manifests — the folder it belongs to is the one that names that digest:

```powershell
$h = (Get-FileHash -LiteralPath <file> -Algorithm SHA256).Hash
Get-ChildItem "<...>\Release Version" -Recurse -Filter "manifest_*.json" |
  Select-String -Pattern $h
```

Two limits to state honestly when reporting a clean verify:

- A matching hash proves **the file has not changed since packaging**, not that
  it was built from the sources you think. That link is `app.commit`, which is
  `null` for pre-version-control releases.
- `release.sap.generated_by_release_flow: false` means the `.SAP` was made
  outside the flow. Its digest was recorded, not verified against the `.srec`
  — and SAP generation is non-deterministic, so it *cannot* be. Provenance for
  that one file rests on `release.sap.source_srec`, not on content.

## Release notes, the changelog, and the tag

Three outputs, one source: the commits between the last release and this one.
`scripts/release_notes.py` produces them; `release_package.py` calls it after
verification passes, so nothing gets a version number until its files have been
hashed back off disk.

| Output | Where | For whom |
|---|---|---|
| `RELEASE_NOTES.md` | in the release folder | whoever receives the firmware — no hashes, no CI churn |
| `CHANGELOG.md` | repo root, newest section on top | us — every commit with scope and short hash |
| the tag message | `v<app_ver>`, annotated | the CI job that builds the GitLab Release page |

Grouping comes from Conventional Commits, enforced per repo by
`tools/ci/hooks/commit-msg` + `tools/ci/lint_commit_msg.py`. `feat`, `fix`,
`perf` and anything breaking describe the product and appear in all three;
`ci`, `chore`, `test`, `build`, `style`, `docs`, `refactor` are counted in the
shipped notes and listed only in the changelog. **A commit that does not parse
is never dropped** — it lands in 其他變更 with its subject intact, which is what
every commit predating the hook looks like.

Three things about this are deliberate and easy to break:

- **The notes go inside the annotated tag, not only into the release folder.**
  That folder is binaries and is not in version control, so notes kept only
  there exist on one machine. The tag is an object every clone has, and the CI
  job reads it with `git tag -l --format=%(contents)` — no script, no checkout
  of the release folder. The tag is created with `--cleanup=verbatim`, or git
  strips every `#` line and silently eats the Markdown headings.
- **The tag is created but never pushed.** Pushing publishes the release and
  fires the pipeline; that is the operator's call. The command is printed.
- **A dirty working tree blocks the tag, not the notes.** Tagging HEAD from a
  dirty tree names a commit that is not what was built — the one claim the tag
  exists to make. Cleanliness is judged *before* the documents are written,
  since writing them dirties the tree.

The range is `<previous v* tag>..HEAD`. On the first release there is no such
tag and the range is the whole history, which the notes say plainly. If that
history is long and predates the convention, pass `--notes-from <rev>` to start
somewhere meaningful.

Preview any of it without writing:

```
python <skill>/scripts/release_notes.py <project> --version 94.22.186.0b1 --check
```

### The GitLab Release page

`ci/ci-common` → `templates/release.yml`. A project opts in with an include,
a `release` stage, and `extends: .release:gitlab`. It runs only on tag pushes
and POSTs the tag message to the Releases API.

Three things it must not be "cleaned up" into:

- It uses `$GITLAB_API` (`http://127.0.0.1:8088/api/v4`), never
  `$CI_API_V4_URL` — D182 cannot resolve `rdgitlab.com`, and the failure
  reads "No such host is known".
- It sends the body as UTF-8 **bytes**. Windows PowerShell 5.1 encodes a string
  body as Latin-1, which returns HTTP 201 with a page full of mojibake — a
  failure nothing reports.
- It sets `[Console]::OutputEncoding` to UTF-8 **before the first `git`
  call**. PowerShell decodes a native program's output with that encoding,
  which on D182 is big5; git writes UTF-8, so the notes are already mojibake
  when read and the UTF-8 send faithfully delivers the damage.

If that GitLab rejects `JOB-TOKEN` on the Releases API, set a masked
`RELEASE_TOKEN` (api scope) on the project and the job switches to
`PRIVATE-TOKEN` on its own.

## How the `.04` gets made

The script generates it directly — the GUI tool is not needed. It ports the
maker tool's cipher (`scripts/fs32k_cipher.py`) and reads the key material from
that tool's `AES_function.h`. Output is byte-identical to the GUI's; that was
verified against a shipped release.

**The key material ships with this skill**, at `keys/AES_function.h`, because
projects do not normally contain the maker tool's source. Resolution order:

1. an `AES_function.h` found anywhere under the project, else
2. the skill's bundled `keys/AES_function.h`.

A project-local header therefore wins, so a product whose key material differs
only has to drop its own header into the project — no config, no code change.
`cipher_header` in `release.json` overrides both. The run always prints which
one it used, tagged `[from project]` or `[bundled with skill]`; quote that line
when recording what a release was built with.

Do **not** reach for a standard AES library: the cipher deviates from FIPS-197
in three ways (swapped `MixColumns`/`ShiftRows`, a pre-expanded 240-byte round
key, and a trailing nibble-substitution pass). See `reference/04-format.md`.

If key material is ever unavailable, run the GUI tool by hand and pass the
result with `--from-04`. The script then validates it without the key — the
checksum trailer must recompute and the ciphertext's block-repetition
fingerprint must match the app image — which catches the common mistake of
shipping a `.04` left over from an earlier build. That fallback is a
build-identity check, not an integrity check: it will not notice an edit of only
a few bits.

## The Cyclone `.SAP` image

A PEmicro standalone-programming image, used to flash boards from a Cyclone
without a PC. It is **not** a format conversion of the `.srec` — it bundles the
flash algorithm with encrypted data.

`scripts/make_sap.ps1` produces it by driving
`C:\PEMicro\cyclone\imageCreation\CreateImage.exe`, which is GUI-only (PEmicro
ships no command-line image creator: `CycloneControlConsole.exe` only talks to
Cyclone hardware, and `sap_convert_console.exe` only upgrades an existing
image's format). The release flow calls it automatically; set
`sap_auto: false` to go back to making it by hand.

**It cannot be verified by content.** Two runs over identical inputs produce
different bytes, so the format carries something random or time-based. What is
assured instead is provenance:

- the config is written by this script, so the algorithm, the source S-record
  and the image description are never hand-picked,
- the result must be newer than the `.srec` it was built from,
- the `manifest_*.json` records the recipe under `release.sap`, including
  `generated_by_release_flow`, which distinguishes an image this flow made from
  one someone dropped in.

An existing `.SAP` is never overwritten — a hand-checked image stays. It is
listed as `--` "made externally, digest recorded", never `OK`: claiming to have
verified a file with no comparable source would be a false assurance. If it is
older than the `.srec` beside it, that is a warning, because a `.SAP` built from
a previous image programs the previous firmware and nothing in either filename
says so.

### Automating a Delphi GUI: what actually mattered

Three things cost a lot of debugging and are worth not rediscovering:

1. **Write `Cyclone_Config.cfg` in the system ANSI codepage, not UTF-8.**
   CreateImage reads it as ANSI, so a UTF-8 config silently corrupts any CJK
   path in it. The tool then cannot open the S-record, drops that step from the
   programming sequence, and the only visible symptom is that 'Disk Only' stops
   opening its dialog.
2. **Type the filename into the save dialog character by character
   (`WM_CHAR`).** `SetWindowText` sets the inner `Edit` but not the
   `ComboBoxEx32` hosting it, which is what the dialog reads on OK — so the
   dialog closes having accepted nothing and no file is written.
3. **Wait for a stable non-zero size.** The image appears at zero length and is
   filled in seconds later; checking once reports failure for an image that
   completes fine.

Never `SendMessage` a click that opens a modal (it deadlocks) and never rely on
`SetForegroundWindow` from a background console (it does not take effect, and
synthesised keystrokes then land in whatever window is focused). Surface the
app's own message boxes rather than dismissing them silently — CreateImage was
reporting the broken config all along.

Manual steps, per `docs/SAP檔案製作教學.pdf`: open CreateImage.exe → choose the
algorithm → choose the `.srec` → confirm the settings → set the image name →
choose the save path → generate.

## Where the version numbers come from

Nothing is typed by hand — every field is read out of the build artefacts, so a
filename cannot disagree with the binary inside it.

- **App version** — the 5 bytes at the `FW_VER` symbol, whose address is read
  from the ELF symbol table (it moves whenever the build changes, so it is never
  hard-coded). Bytes `5e 16 b9 02 41` → `94.22.185.2b1`.
- **Bootloader version** — the 5 bytes at `ADDR_BL_VER` (`0x8000`, from
  `inc/main.h`) in the **Combine** image.
- **Version byte 5** packs class and number: `(class << 6) | number`, with
  class `0=a 1=b 2=rc 3=r` per group `A` of `parameter.ini`. So `0x41` → `b1`,
  `0xCA` → `r10`.
- **ex_info** — the `@B-FF-` default entry of `parameter.ini`, normally `V1.0`.
  This deliberately matches the shipping tool, which uses the default rather
  than the app's own `FW_EX_INFO` byte. Override per project with `ex_info` in
  `release.json` only if a project genuinely differs.

## Consistency checks (why a release gets blocked)

The `Debug` and `Combine` folders are built separately and drift apart easily —
this is the most common real defect, and it silently ships a `.04` and a `.srec`
containing *different firmware*. Before writing anything the script verifies:

1. The app version inside the Combine image equals the one in the Debug image.
2. The app region is byte-identical between the two images.
3. A bootloader is actually present at `ADDR_BL_VER`.
4. The app image fits inside the `.04` window.
5. Flash security: FSEC (`0x40C`) in the Combine image is `0xFF` (secured).
6. The project's `release.json` sets `extra_files`, and every document in it
   exists and resolves to exactly one file.
7. No source file is newer than the images (see below).
8. The release folder does not already hold files for this version, unless
   `--overwrite` says to replace them.

Check 7 exists because checks 1 and 2 have a blind spot. Rebuilding only one
configuration makes the two disagree, which they catch — but if *neither* is
rebuilt after a source edit, the pair stays perfectly consistent while shipping
the previous firmware. Comparing mtimes is a heuristic (copying a file updates
it), so when it fires spuriously the answer is still to rebuild, not to force.

Check 8 protects a delivered folder. Re-releasing a version that customers
already have silently replaces what was shipped; if the intent really is to
replace it, verify first with `--verify-against` and then pass `--overwrite`.

Any failure blocks the release. **Rebuild both configurations and re-run**
rather than reaching for `--force`; forcing produces a release whose two files
disagree.

Check 5 is the one with no other safety net. `0xFE` is the bench setting, and a
board delivered with it can have its firmware read out — while the filenames,
sizes and version numbers look exactly the same as a correct release. It is read
from the **Combine srec being shipped**, not from the bootloader `.bin` on disk,
because the `.bin` can have been switched since Combine was linked. An address
missing from the image is an error too, never a pass: absent bytes read back as
the `0xFF` pad, which is precisely the value that would otherwise look correct.

To fix a `0xFE`: run the `🔒 切回量產版` task, then **rebuild Combine** —
switching touches the linker script, so without the rebuild the old image is
still what ships.

## Per-project settings

`release.json` in the project directory. `extra_files` is required (see below);
every other key is optional and defaults to the value shown.

```json
{
  "app_build_dir":     "Debug",
  "combine_build_dir": "Combine",
  "release_dir":       "docs/Release Version",
  "release_subdir":    "{app_ver}",
  "extra_files":       ["D:/03. Documents/02. Controller Release/半成品檢測說明_VS-94G008 V2.1.pdf"],
  "app_base_addr":     "0x10000",
  "bl_ver_addr":       "0x8000",
  "image_size":        "0x20000",
  "fsec_addr":         "0x40C",
  "fsec_expect":       "0xFF",
  "pad_byte":          "0xFF",
  "ex_info":           "default",
  "cipher_header":     null,
  "buff_size":         1024,
  "tail_blocks":       17,
  "source_globs":      ["src/*.c", "inc/*.h", "Project_Settings/Linker_Files/*.ld"],
  "sap_name":          "[a]{app_ver}[b]{bl_ver}.SAP",
  "sap_required":      false,
  "sap_auto":          true,
  "sap_timeout_sec":   180,
  "release_notes":     true,
  "changelog":         true,
  "changelog_path":    "CHANGELOG.md",
  "tag_release":       true,
  "tag_name":          "v{app_ver}",
  "tag_pattern":       "v*",
  "manifest_name":     "manifest_[a]{app_ver}[b]{bl_ver}.json",
  "cyclone": {
    "device":        "NXP_S32K1xx_S32K144F512M15",
    "algorithm":     "C:/PEMicro/cyclone/supportfiles/supportFiles_ARM/NXP/S32K1xx/freescale_s32k144f512m15_pflash_dflash_eeprom.arp",
    "power_voltage": "5.0"
  },
  "manifest":          true,
  "manifest_script":   null,
  "build": {
    "make":         "C:/NXP/S32DS_ARM_v2018.R1/utils/msys32/usr/bin/make.exe",
    "path_prepend": ["C:/NXP/S32DS_ARM_v2018.R1/utils/msys32/usr/bin",
                     "C:/NXP/S32DS_ARM_v2018.R1/Cross_Tools/gcc-arm-none-eabi-4_9/bin"],
    "jobs":         8
  }
}
```

`source_globs` are the files check 7 watches. `manifest_script` overrides the
search for `tools/ci/checks.py`, which is otherwise looked for in the project's
parent directories. `build` is only consulted by `--build`; a machine with S32DS
installed elsewhere sets it here once.

`release_subdir` names the per-release folder; `{app_ver}`, `{bl_ver}` and
`{date}` are substituted, and `""` puts the files straight into `release_dir`.

`extra_files` are the documents shipped with every release, and they have no
default: each customer has its own test instructions, so every project lists
its own, and a project whose `release.json` does not set the key fails the
release (`[]` ships no document, on purpose). The test instructions are kept in
`D:/03. Documents/02. Controller Release/`:

| Customer | Test instructions |
|---|---|
| 為昇科 | `半成品檢測說明_VS-94G008 V2.1.pdf` (since b10, 2026-10-16) |
| 為升電裝 | `半成品檢測說明_C001-022NA1-S0_V1.0.pdf` |

Setting up a project that has no `release.json` yet: ask which customer it is
for rather than guessing from the board or the folder name. Paths may be
absolute or project-relative, may contain a glob (matching more than one file is
an error rather than a guess), and may carry `{app_ver}` / `{bl_ver}` /
`{date}`, so a per-release document can be named for the version it belongs to.

A listed document that cannot be found blocks the release: shipping images
without the test paperwork is a silently incomplete delivery, so it is treated
like any other failed check.

`cipher_header` forces a specific `AES_function.h`, overriding both the project
search and the skill's bundled copy. `buff_size` and
`tail_blocks` mirror the maker tool's loop and together fix the payload at
`0x20000`; leave them alone unless that tool changes. `pad_byte` is the filler
for addresses missing from an S-record when reading version bytes — it is not
the `.04` padding, which is always zero.

## Extending this process

The procedure is expected to grow. Keep the split that makes that cheap:

- **`SKILL.md`** — the procedure and its rationale. Update when the *steps*
  change (a new artefact, a new destination, a new check).
- **`scripts/release_package.py`** — the mechanics. New validation goes in
  `consistency_checks()`; new outputs go in `collect()` (name) plus `main()`
  (write). Keep it standard-library only: these projects deliberately avoid a
  pip step.
- **`scripts/release_notes.py`** — the notes, the changelog entry and the tag
  message. New commit types go in `TYPES`, which also decides whether a type
  reaches the customer-facing document. It self-tests its parser on every run.
- **`scripts/fs32k_cipher.py`** — the port of the maker tool's cipher. Touch it
  only if that tool's algorithm changes; the tables are read from the vendor's
  header rather than baked in, so new key material needs no code change.
- **`keys/AES_function.h`** — the shared key material every project uses. If the
  vendor reissues it, replace this file and re-verify with `--verify-against`
  against a past release before shipping anything from it.
- **`reference/04-format.md`** — the binary formats. Update when a tool or file
  layout changes.

After changing the packing code, re-run with `--verify-against` on a previous
release to prove the output is still byte-identical.

## When a project was copied from another machine

These project folders get copied between people, and the build folders are
copied with them. `.cproject` is portable (it uses `${ARM_EWL_DIR}` and
`${ProjDirPath}`), but the files S32DS *generates* from it are not — they hold
absolute paths, so a copied project builds only on the machine that made it.

Symptom: `arm-none-eabi-gcc.exe: error: ewl_c9x_noio.specs: No such file or
directory`, or `make: *** No rule to make target '<someone's path>/...ld'`.
The first is a wrong `--sysroot` (the specs file lives under it), the second is
the linker-script dependency in the makefile.

Two places need repointing, in `Debug/` and `Combine/` alike:

- every `*.args` — the EWL include paths, `--sysroot`, `-I`, `-L`, and the `-T`
  linker script,
- `makefile` line ~63 — the `.elf` target's linker-script dependency.

Rewrite the other machine's S32DS install path to this one's, and the other
user's project path to `../`, which is what a locally generated build uses:

```
D:/program/S32DS/NXP/S32DS_ARM_v2018      ->  C:/NXP/S32DS_ARM_v2018.R1
C:/Users/<them>/.../S32DS_VS_94G002_1u03/ ->  ../
```

Compare against a sibling project that does build before assuming the mapping.
Back the originals up first; the substitution is mechanical but touches dozens
of files.

## Notes

- `S12G_ProduceImage_V4(auto)/image.bat` is the **legacy S12G** chain. It reads
  the version from a fixed offset that is wrong for S32K parts (it yields
  `0.0.0.0rc0`) and emits a different payload format. Do not use it for these
  projects; it is superseded by this skill.
- `FS32K_04_file_maker_v1.1b.exe` is the GUI tool this script replaces, and its
  C++ source is the authority for the `.04` format. Keep both with the project:
  the source supplies the key material, and the exe stays useful as a
  cross-check — its output should be byte-identical to the script's.
