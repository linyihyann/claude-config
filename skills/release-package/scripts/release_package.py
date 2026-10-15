#!/usr/bin/env python3
"""Standardised firmware release packaging.

Produces, for one S32DS project:

  1. <app_ver>-<ex_info>_withchecksum.04   -- AES image for CAN flashing
  2. [YYMMDD][a]<app_ver>[b]<bl_ver>.srec  -- renamed Combine output
  3. both copied into docs/Release Version/

Everything is derived from the build artefacts themselves (ELF symbol table +
S-record contents), so the names cannot drift from what is actually in the
binary. Standard library only -- no pip install needed.

Usage:
    python release_package.py <project_dir> [--check] [--date YYMMDD]
                              [--verify-against FILE] [--force]

    --check           validate and print the plan, write nothing
    --date            override the date stamp (default: today)
    --verify-against  byte-compare the generated .04 with a reference file
    --force           package even if consistency checks fail
"""
import argparse
import datetime as _dt
import glob as _glob
import hashlib
import json
import locale
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs32k_cipher  # noqa: E402
import release_notes  # noqa: E402

# ---------------------------------------------------------------- defaults --
DEFAULTS = {
    "app_build_dir": "Debug",
    "combine_build_dir": "Combine",
    "release_dir": "docs/Release Version",
    # subfolder under release_dir, one per release; {app_ver} {bl_ver} {date}
    "release_subdir": "{app_ver}",
    # "extra_files" -- the documents shipped alongside the images -- has no
    # default: each customer has its own test instructions, so every project
    # names them in its release.json and a project that does not is an error.
    "app_base_addr": "0x10000",   # ADDR_APP in inc/main.h
    "bl_ver_addr": "0x8000",      # ADDR_BL_VER in inc/main.h
    "image_size": "0x20000",      # .04 payload size
    "fsec_addr": "0x40C",         # FSEC in the S32K144 Flash Configuration Field
    "fsec_expect": "0xFF",        # 0xFF = secured; 0xFE is the bench setting
    "pad_byte": "0xFF",           # filler for addresses absent from the srec
    "ex_info": "default",         # 'default' -> parameter.ini @B-FF- entry
    "cipher_header": None,        # AES_function.h; auto-discovered if unset
    "buff_size": 1024,            # maker tool's chunk size
    "tail_blocks": 17,            # trailing all-zero buffers it appends
    # sources whose mtime must not be newer than the build outputs
    "source_globs": ["src/*.c", "inc/*.h", "Project_Settings/Linker_Files/*.ld"],
    # Cyclone standalone-programming image, made by hand with PEmicro
    # CreateImage.exe (GUI only). Tracked here, not generated.
    "sap_name": "[a]{app_ver}[b]{bl_ver}.SAP",
    "sap_required": False,
    "sap_auto": True,             # drive CreateImage.exe to make it
    "sap_script": None,           # default: make_sap.ps1 beside this file
    "sap_timeout_sec": 180,
    "cyclone": {
        "device": "NXP_S32K1xx_S32K144F512M15",
        "algorithm": "C:/PEMicro/cyclone/supportfiles/supportFiles_ARM/NXP/"
                     "S32K1xx/freescale_s32k144f512m15_pflash_dflash_eeprom.arp",
        "power_voltage": "5.0",
    },
    # Release notes, the accumulating changelog, and the tag that anchors the
    # *next* release's commit range. See release_notes.py.
    "release_notes": True,
    "changelog": True,
    "changelog_path": "CHANGELOG.md",   # relative to the repo root
    "tag_release": True,
    "tag_name": "v{app_ver}",
    "tag_pattern": "v*",                # which tags count as previous releases
    # release record, produced by the repo's own tools/ci/checks.py
    "manifest": True,
    "manifest_name": "manifest_[a]{app_ver}[b]{bl_ver}.json",
    "manifest_script": None,      # auto-discovered: <repo>/tools/ci/checks.py
    # used by --build
    "build": {
        "make": "C:/NXP/S32DS_ARM_v2018.R1/utils/msys32/usr/bin/make.exe",
        "path_prepend": [
            "C:/NXP/S32DS_ARM_v2018.R1/utils/msys32/usr/bin",
            "C:/NXP/S32DS_ARM_v2018.R1/Cross_Tools/gcc-arm-none-eabi-4_9/bin",
        ],
        "jobs": 8,
    },
}

# parameter.ini group A: version class. byte = (class << 6) | number
VER_CLASS = {0: "a", 1: "b", 2: "rc", 3: "r"}


class Fail(Exception):
    pass


# ------------------------------------------------------------------ srec ----
def parse_srec(path):
    """Return {address: byte} for all S1/S2/S3 data records."""
    mem = {}
    with open(path, "r", errors="replace") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if len(line) < 4 or line[0] != "S" or line[1] not in "123":
                continue
            alen = {"1": 2, "2": 3, "3": 4}[line[1]]
            try:
                count = int(line[2:4], 16)
                body = bytes.fromhex(line[4:4 + count * 2])
            except ValueError:
                raise Fail("%s:%d: malformed S-record" % (path, lineno))
            addr = int.from_bytes(body[:alen], "big")
            for i, b in enumerate(body[alen:-1]):
                mem[addr + i] = b
    if not mem:
        raise Fail("no data records found in %s" % path)
    return mem


def read_mem(mem, addr, n, pad=0xFF):
    return bytes(mem.get(addr + i, pad) for i in range(n))


# ------------------------------------------------------------------- elf ----
def elf_symbol(path, name):
    """Address of `name` in an ELF32/64 symbol table, or None."""
    d = open(path, "rb").read()
    if d[:4] != b"\x7fELF":
        raise Fail("%s is not an ELF file" % path)
    is64 = d[4] == 2
    e = "<" if d[5] == 1 else ">"
    if is64:
        shoff = struct.unpack_from(e + "Q", d, 0x28)[0]
        shentsize, shnum, _ = struct.unpack_from(e + "HHH", d, 0x3A)
    else:
        shoff = struct.unpack_from(e + "I", d, 0x20)[0]
        shentsize, shnum, _ = struct.unpack_from(e + "HHH", d, 0x2E)
    secs = []
    for i in range(shnum):
        o = shoff + i * shentsize
        f = e + ("IIQQQQIIQQ" if is64 else "IIIIIIIIII")
        nm, ty, fl, ad, off, sz, lk, inf, al, ent = struct.unpack_from(f, d, o)
        secs.append((ty, off, sz, lk, ent))
    for ty, off, sz, lk, ent in secs:
        if ty != 2 or not ent:          # SHT_SYMTAB
            continue
        _, stoff, stsz, _, _ = secs[lk]
        stab = d[stoff:stoff + stsz]
        for o in range(off, off + sz, ent):
            if is64:
                nm, info, other, shndx, val, _ = struct.unpack_from(e + "IBBHQQ", d, o)
            else:
                nm, val, _, info, other, shndx = struct.unpack_from(e + "IIIBBH", d, o)
            end = stab.find(b"\0", nm)
            if stab[nm:end].decode("utf-8", "replace") == name:
                return val
    return None


# --------------------------------------------------------- parameter.ini ----
def parse_parameter_ini(path):
    """Return {'A': {code: name, 'FF': name}, 'B': {...}, ...}.

    Lines look like `@B-74-C_BV1.0`. Per the file's own header the middle field
    is a decimal code; the literal `FF` marks that group's default entry.
    """
    groups = {}
    if not path or not os.path.exists(path):
        return groups
    with open(path, "r", errors="replace") as fh:
        for line in fh:
            m = re.match(r"^@([A-Z])-([0-9]+|FF)-(.+?)\s*$", line.strip())
            if m:
                groups.setdefault(m.group(1), {})[m.group(2)] = m.group(3)
    return groups


def version_string(b5):
    """5 raw bytes -> '94.22.185.2b1'."""
    cls = VER_CLASS.get(b5[4] >> 6, "rc")
    return "%d.%d.%d.%d%s%d" % (b5[0], b5[1], b5[2], b5[3], cls, b5[4] & 0x3F)


# ------------------------------------------------------------ discovery -----
def pick_one(dirpath, ext, elf_stem=None):
    """Choose the single build artefact with `ext` in dirpath.

    Folders here often keep renamed copies alongside the live output (the local
    habit is to append `_old`), so an exact `<stem><ext>` match wins over any
    suffixed sibling. Only when nothing matches exactly does it fall back to the
    newest file, and then it says so -- picking the wrong image would ship the
    wrong firmware silently.
    """
    if not os.path.isdir(dirpath):
        raise Fail("missing build directory: %s" % dirpath)
    hits = [os.path.join(dirpath, f) for f in os.listdir(dirpath)
            if f.lower().endswith(ext)]
    if not hits:
        raise Fail("no %s file in %s -- has the project been built?" % (ext, dirpath))
    if len(hits) == 1:
        return hits[0]
    if elf_stem:
        exact = [h for h in hits
                 if os.path.basename(h).lower() == (elf_stem + ext).lower()]
        if exact:
            return exact[0]
        stemmed = [h for h in hits if os.path.basename(h).startswith(elf_stem)]
        if len(stemmed) == 1:
            return stemmed[0]
        if stemmed:
            hits = stemmed
    hits.sort(key=os.path.getmtime, reverse=True)
    sys.stderr.write(
        "warning: %d %s files in %s and none is an exact match for the ELF "
        "name; using the newest, %s (%s). Remove the stale copies if this is "
        "not the build you mean to release.\n"
        % (len(hits), ext, os.path.basename(dirpath), os.path.basename(hits[0]),
           _dt.datetime.fromtimestamp(os.path.getmtime(hits[0])).strftime("%Y-%m-%d %H:%M")))
    return hits[0]


def run_make(project, cfg, config_dir):
    """Build one S32DS configuration with make. Raises Fail on a bad build."""
    b = cfg.get("build") or {}
    make = b.get("make") or "make"
    cwd = os.path.join(project, config_dir)
    if not os.path.isdir(cwd):
        raise Fail("cannot build %s: no such directory" % cwd)
    env = dict(os.environ)
    prepend = [p for p in (b.get("path_prepend") or []) if p]
    if prepend:
        env["PATH"] = os.pathsep.join([os.path.normpath(p) for p in prepend] + [env.get("PATH", "")])
    cmd = [make, "-j%d" % int(b.get("jobs") or 1), "all"]
    print("building %s ..." % config_dir, flush=True)
    proc = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace")
    if proc.returncode != 0:
        tail = "\n".join(proc.stdout.strip().splitlines()[-25:])
        raise Fail("build of %s failed (exit %d):\n%s\n\n"
                   "If the paths in the output belong to another machine, see "
                   "'When a project was copied from another machine' in SKILL.md."
                   % (config_dir, proc.returncode, tail))
    for line in proc.stdout.splitlines():
        if "warning:" in line:
            continue
        if line.startswith("Finished building target") or line.strip().startswith("text"):
            print("  " + line.strip())
    print("  %s: ok" % config_dir)


def newest_source(project, cfg):
    """(path, mtime) of the most recently edited source file, or None."""
    newest = None
    for pat in cfg.get("source_globs") or []:
        for p in _glob.glob(os.path.join(project, pat)):
            m = os.path.getmtime(p)
            if newest is None or m > newest[1]:
                newest = (p, m)
    return newest


def write_manifest(project, cfg, info, outdir, released, sap_recipe=None):
    """Record what this release consists of, via the repo's own manifest tool.

    Reuses tools/ci/checks.py rather than reimplementing it: that script already
    knows how to read the bootloader fields, the toolchain version and the image
    segments, and it is the file the rest of CI trusts.
    """
    script = cfg.get("manifest_script")
    if script:
        script = script if os.path.isabs(script) else os.path.join(project, script)
    else:
        probe = project
        for _ in range(4):
            probe = os.path.dirname(probe)
            cand = os.path.join(probe, "tools", "ci", "checks.py")
            if os.path.exists(cand):
                script = cand
                break
    if not script or not os.path.exists(script):
        return None, "no tools/ci/checks.py found; skipped"

    repo = os.path.dirname(os.path.dirname(os.path.dirname(script)))
    name = (cfg.get("manifest_name") or "manifest.json").format(
        app_ver=info["app_ver"], bl_ver=info["bl_ver"])
    dest = os.path.join(outdir, name)
    proc = subprocess.run(
        [sys.executable, script, "manifest", "--config", cfg["combine_build_dir"],
         "--out", dest],
        cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace")
    if proc.returncode != 0 or not os.path.exists(dest):
        raise Fail("manifest generation failed (exit %d):\n%s"
                   % (proc.returncode, proc.stdout.strip()[-2000:]))

    # Augment it with what only this script knows: the decoded version strings
    # and the files actually shipped. checks.py prints the raw 5th byte as a
    # number ("94.22.185.2.65"); the release name decodes it ("94.22.185.2b1"),
    # and a record carrying both spellings of one version invites mistakes.
    with open(dest, "r", encoding="utf-8") as fh:
        man = json.load(fh)
    man.setdefault("app", {}).setdefault("version", {})["string"] = info["app_ver"]
    man["bootloader_version_string"] = info["bl_ver"]
    man["release"] = {
        "folder": os.path.basename(outdir),
        "app_version": info["app_ver"],
        "bootloader_version": info["bl_ver"],
        "ex_info": info["ex_name"],
        "cipher_key_source": info["cipher_from"],
        "files": [{"name": os.path.basename(p), "size_bytes": os.path.getsize(p),
                   "sha256": sha256(p)} for _, p, _, _ in released],
    }
    if sap_recipe:
        man["release"]["sap"] = sap_recipe
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(man, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return dest, None


def iso_date(date_stamp):
    """YYMMDD (filename form) -> YYYY-MM-DD (document form)."""
    return _dt.datetime.strptime(date_stamp, "%y%m%d").strftime("%Y-%m-%d")


def tag_name_for(cfg, info, date_stamp):
    return (cfg.get("tag_name") or "v{app_ver}").format(
        app_ver=info["app_ver"], bl_ver=info["bl_ver"], date=date_stamp)


def notes_plan(project, cfg, info, args, date_stamp):
    """What the notes step would do. Returns (lines_to_print, facts_or_None).

    Kept apart from doing it so --check can show the range and the tag before
    anything is written -- the same reason the filenames are printed first.
    """
    lines = []
    try:
        repo = release_notes.repo_root(project)
    except release_notes.Fail:
        return (["release notes  : skipped -- not a git repository, so there is "
                 "no history to read"], None)

    rc, status = release_notes.git(repo, ["status", "--porcelain"])
    clean = rc == 0 and not status.strip()
    since = args.notes_from or release_notes.previous_tag(
        repo, cfg.get("tag_pattern") or "v*")
    _, head = release_notes.git(repo, ["rev-parse", "--short", "HEAD"])

    try:
        _, _, facts = release_notes.build(
            project, info["app_ver"], info["bl_ver"], iso_date(date_stamp),
            since=since, tag_pattern=cfg.get("tag_pattern") or "v*")
    except release_notes.Fail as exc:
        return (["release notes  : cannot be produced -- %s" % exc], None)

    lines.append("notes range    : %s..HEAD (%s)  %d commits"
                 % (since or "(whole history)", head.strip(), facts["count"]))
    lines.append("                 %d 產品面 / %d 內部 / %d 相容性變更 / %d 無法解析"
                 % (facts["customer"], facts["internal"],
                    facts["breaking"], facts["unparsed"]))
    tag = tag_name_for(cfg, info, date_stamp)
    rc, _ = release_notes.git(repo, ["rev-parse", "--verify", "--quiet",
                                     "refs/tags/" + tag])
    if rc == 0:
        lines.append("tag            : %s already exists (left alone)" % tag)
    elif not clean:
        lines.append("tag            : %s would be SKIPPED -- working tree is dirty"
                     % tag)
    else:
        lines.append("tag            : %s -> HEAD (%s)" % (tag, head.strip()))
    facts["repo"] = repo
    facts["clean"] = clean
    facts["since"] = since
    facts["tag"] = tag
    return lines, facts


def write_release_docs(project, cfg, info, outdir, args, date_stamp):
    """Write RELEASE_NOTES.md and CHANGELOG.md, then tag the commit they describe.

    The order is deliberate. Whether the tree is clean is decided *before* the
    two documents are written, because writing them dirties it. A release tag
    placed on a tree that was already dirty names a commit that is not what was
    built, which is the single thing the tag exists to rule out -- and once it
    is pushed, that claim is what everyone else reads.

    The notes go into the tag's own message, not only into the release folder.
    That folder is full of binaries and is not in version control, so notes kept
    only there exist on one machine. An annotated tag is an object in the repo:
    it travels with every clone, cannot be edited without moving the tag, and is
    readable anywhere with `git tag -l --format=%(contents)` -- which is exactly
    how the CI job builds the GitLab Release page, with no script and no
    checkout of this folder needed.

    The tag is never pushed from here. Pushing publishes the release to everyone
    watching the repo and triggers the release pipeline; that is a decision for
    whoever is doing the release, so the command is printed instead.
    """
    want_notes = cfg.get("release_notes") and not args.no_notes
    want_tag = cfg.get("tag_release") and not args.no_tag
    if not (want_notes or want_tag):
        return

    try:
        repo = release_notes.repo_root(project)
    except release_notes.Fail as exc:
        print("release notes: skipped -- %s" % exc)
        return

    rc, status = release_notes.git(repo, ["status", "--porcelain"])
    clean_before = rc == 0 and not status.strip()
    pattern = cfg.get("tag_pattern") or "v*"
    since = args.notes_from or release_notes.previous_tag(repo, pattern)

    print()
    notes = None
    if want_notes:
        notes, entry, facts = release_notes.build(
            project, info["app_ver"], info["bl_ver"], iso_date(date_stamp),
            since=since, tag_pattern=pattern)
        path = os.path.join(outdir, "RELEASE_NOTES.md")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(notes)
        print("release notes  : %s  (%d commits: %d 產品面 / %d 內部)"
              % (os.path.basename(path), facts["count"],
                 facts["customer"], facts["internal"]))
        if facts["unparsed"]:
            print("                 %d 筆不符 Conventional Commits，已原樣放進"
                  "「其他變更」" % facts["unparsed"])

        if cfg.get("changelog"):
            cl = os.path.join(repo, cfg.get("changelog_path") or "CHANGELOG.md")
            print("changelog      : %s"
                  % release_notes.prepend_changelog(cl, entry, info["app_ver"]))

    if want_tag:
        tag = tag_name_for(cfg, info, date_stamp)
        rc, _ = release_notes.git(repo, ["rev-parse", "--verify", "--quiet",
                                         "refs/tags/" + tag])
        if rc == 0:
            _, at = release_notes.git(repo, ["rev-list", "-n", "1", tag])
            _, head = release_notes.git(repo, ["rev-parse", "HEAD"])
            if at.strip() == head.strip():
                print("tag            : %s already points at HEAD" % tag)
            else:
                print("WARNING: tag %s exists but points at %s, not HEAD (%s). "
                      "Left alone -- moving a release tag silently changes what "
                      "an already-delivered version refers to."
                      % (tag, at.strip()[:8], head.strip()[:8]))
        elif not clean_before:
            print("WARNING: not tagging. The working tree had uncommitted changes "
                  "before this run, so %s would name a commit that is not what "
                  "was built. Commit those changes, then tag by hand:" % tag)
            print("             git tag -a %s -m \"release %s (bootloader %s)\""
                  % (tag, info["app_ver"], info["bl_ver"]))
        else:
            # -F rather than -m: the notes can run to thousands of characters on
            # a first release, and Windows caps a command line at ~32k. A tag
            # that silently failed to be created is the worst outcome here --
            # the release folder would exist with nothing anchoring it.
            body = notes if notes else ("release %s (bootloader %s)\n"
                                        % (info["app_ver"], info["bl_ver"]))
            fd, msg_file = tempfile.mkstemp(suffix=".md", text=False)
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(body)
                # --cleanup=verbatim, or git strips every line starting with '#'
                # as a comment -- which silently eats the Markdown headings and
                # leaves the tag holding notes with no section titles.
                rc, out = release_notes.git(
                    repo, ["tag", "-a", tag, "--cleanup=verbatim", "-F", msg_file])
            finally:
                os.remove(msg_file)
            if rc != 0:
                print("WARNING: could not create tag %s: %s" % (tag, out.strip()))
            else:
                print("tag            : %s created on HEAD%s"
                      % (tag, "，發行說明已寫進 tag 訊息" if notes else ""))
                print("                 未推送。確認後：git push origin %s" % tag)

    if want_notes:
        print("                 RELEASE_NOTES.md 與 CHANGELOG.md 尚未 commit。")


def write_cyclone_config(path, cfg, info, srec_path, sap_name):
    """The recipe CreateImage.exe consumes, so the GUI step is load-and-click.

    CreateImage.exe is GUI-only, so the image itself cannot be produced here.
    Writing its configuration is the next best thing: it pins the algorithm, the
    source S-record and the image name, which is where picking by hand goes
    wrong.
    """
    cy = cfg.get("cyclone") or {}
    lines = [
        "; Generated by release_package.py -- load this in CreateImage.exe",
        "; Silicon Architecture is ARM Based (Kinetis, LPC, etc.)",
        ";",
        ":RESETDELAY 0",
        ":DEVICE %s" % cy.get("device", ""),
        ":USESWD 0",
        ":DEBUGFREQUENCY 10000",
        ":PROVIDEPOWER",
        ":POWERVOLTAGE %s" % cy.get("power_voltage", "5.0"),
        ":POWERDOWNDELAY 250",
        ":POWERUPDELAY   250",
        ":KEEPPOWERON 1",
        ":NEWIMAGE",
        ":DESCRIBEIMAGE %s" % os.path.splitext(sap_name)[0],
        "CM  %s" % os.path.normpath(cy.get("algorithm", "")),
        "SS   %s" % os.path.normpath(srec_path),
        "EN  ;Erase if not Blank",
        "PM  ;Program Module",
        "VC  ;Verify Checksum",
    ]
    # ANSI, not UTF-8. CreateImage.exe reads this file in the system codepage,
    # so a UTF-8 config silently corrupts any non-ASCII path in it: the S-record
    # line comes back mangled, the tool cannot open the file, and it drops that
    # step from the programming sequence. The only visible symptom is that
    # 'Disk Only' later does nothing.
    enc = "mbcs" if os.name == "nt" else locale.getpreferredencoding(False)
    with open(path, "w", encoding=enc, errors="replace", newline="\r\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def sap_provenance(cfg, srec_path, sap_name, generated):
    """What the .SAP was built from, for the manifest.

    The image itself cannot be checked against the .srec -- two runs over
    identical inputs give different bytes -- so this record is the only thing
    that ties one to the other. Paths are reduced to basenames: absolute ones
    describe this machine, not the release.
    """
    cy = cfg.get("cyclone") or {}
    return {
        "device": cy.get("device", ""),
        "algorithm": os.path.basename(cy.get("algorithm", "")),
        "describe": os.path.splitext(sap_name)[0],
        "source_srec": os.path.basename(srec_path),
        "generated_by_release_flow": bool(generated),
    }


def generate_sap(outdir, cfg, info, srec_path, sap_name, cfg_path):
    """Produce the Cyclone .SAP by driving CreateImage.exe.

    The image cannot be checked against the .srec by content: two runs over
    identical inputs give different bytes, so the format carries something
    random or time-based. What can be assured instead is the *provenance* --
    the config is written by this script (so the algorithm, the source S-record
    and the description are never hand-picked) and the result must be newer
    than the .srec it was built from.
    """
    script = cfg.get("sap_script")
    if not script:
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_sap.ps1")
    if not os.path.exists(script):
        return None, "make_sap.ps1 not found at %s" % script

    dest = os.path.join(outdir, sap_name)
    describe = os.path.splitext(sap_name)[0]

    # Build in a short ASCII working directory, then copy the result in.
    #
    # CreateImage.exe will happily read an S-record from a long path with CJK
    # characters -- that is only named inside the config -- but giving it such a
    # path for the config or the output makes it fail silently: 'Disk Only'
    # stops opening its dialog at all. These release folders are ~200 characters
    # and contain CJK, so never hand the tool one.
    work = os.path.join(tempfile.gettempdir(), "sap_build")
    os.makedirs(work, exist_ok=True)
    work_cfg = os.path.join(work, "Cyclone_Config.cfg")
    write_cyclone_config(work_cfg, cfg, info, srec_path, sap_name)
    work_out = os.path.join(work, "image.SAP")
    if os.path.exists(work_out):
        os.remove(work_out)

    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script,
           "-Config", work_cfg, "-Output", work_out, "-Describe", describe,
           "-TimeoutSec", str(as_int(cfg.get("sap_timeout_sec") or 180))]
    print("generating %s (CreateImage.exe, this takes a moment) ..." % sap_name, flush=True)
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace")
    for line in proc.stdout.splitlines():
        if line.strip() and not line.startswith("WARNING: filename box"):
            print("  " + line.strip())
    if proc.returncode != 0 or not os.path.exists(work_out):
        return None, "CreateImage.exe produced no image (exit %d)" % proc.returncode
    shutil.copy2(work_out, dest)
    if os.path.getmtime(dest) < os.path.getmtime(srec_path):
        return None, ("%s is older than the .srec it should have been built from"
                      % sap_name)
    return dest, None


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_extras(patterns, project, fields=None):
    """Turn each configured document into exactly one existing source path.

    Entries may carry {app_ver} / {bl_ver} / {date}, so a per-release document
    such as a filled-in test report can be named for the version it belongs to
    and still be picked up automatically.
    """
    out, missing = [], []
    for pat in patterns:
        if fields:
            try:
                pat = pat.format(**fields)
            except (KeyError, IndexError):
                pass
        p = pat if os.path.isabs(pat) else os.path.join(project, pat)
        if any(c in p for c in "*?["):
            hits = sorted(_glob.glob(p))
            if len(hits) == 1:
                out.append(hits[0])
            elif not hits:
                missing.append((pat, "no file matches"))
            else:
                missing.append((pat, "matches %d files, ambiguous: %s"
                                % (len(hits), ", ".join(os.path.basename(h) for h in hits))))
        elif os.path.isfile(p):
            out.append(p)
        else:
            missing.append((pat, "not found"))
    return out, missing


def verify_written(pairs):
    """Re-read each written file and compare it with what it came from.

    Reads back from disk rather than trusting the write: a truncated copy or a
    file another tool replaced in between would otherwise ship unnoticed.
    """
    rows, bad = [], 0
    for label, written, source, expect_bytes in pairs:
        got = sha256(written)
        if source is None:
            # Produced outside this script (the Cyclone .SAP). There is nothing
            # to compare against, so record its digest rather than claim it was
            # verified -- saying "OK" here would be a false assurance.
            rows.append((None, label, "made externally, digest recorded", got))
            continue
        if expect_bytes is not None:
            want = hashlib.sha256(expect_bytes).hexdigest()
            src_name = source
        else:
            want = sha256(source)
            src_name = os.path.basename(source)
        ok = got == want
        if not ok:
            bad += 1
        rows.append((ok, label, src_name, got))
    return rows, bad


def load_config(project):
    cfg = dict(DEFAULTS)
    path = os.path.join(project, "release.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    return cfg, (path if os.path.exists(path) else None)


def as_int(v):
    return v if isinstance(v, int) else int(str(v), 0)


# --------------------------------------------------------------- packing ----
def validate_04(blob, image, size):
    """Check a .04 against an app image without knowing the key.

    The payload is ECB, so the map between plaintext and ciphertext blocks is a
    bijection: equal plaintext blocks encrypt to equal ciphertext blocks and
    nothing else collides. A .04 built from a different image would break that
    pattern, so this pins the file to this build without decrypting anything.

    What it catches: a .04 left over from another build, a stale or truncated
    file, a corrupted checksum trailer. What it cannot catch: an edit small
    enough to leave every block's uniqueness unchanged (a handful of flipped
    bits). It is a build-identity check, not an integrity check on the
    ciphertext -- only the key would give that.
    """
    out = []
    if len(blob) != size + 8:
        out.append("wrong size: %d bytes, expected %d" % (len(blob), size + 8))
        return out
    ct, tail = blob[:size], blob[size:]
    want = struct.pack("<I", sum(ct) & 0xFFFFFFFF) * 2
    if tail != want:
        out.append("checksum trailer is %s, recomputed %s" % (tail.hex(), want.hex()))

    pb = [image[i:i + 16] for i in range(0, size, 16)]
    cb = [ct[i:i + 16] for i in range(0, size, 16)]
    p2c, c2p, bad = {}, {}, 0
    for p, c in zip(pb, cb):
        if p2c.setdefault(p, c) != c:
            bad += 1
        if c2p.setdefault(c, p) != p:
            bad += 1
    if bad:
        out.append("block structure does not match this build (%d violations) -- "
                   "this .04 was made from different firmware" % bad)
    elif len(p2c) != len(c2p):
        out.append("block counts disagree: %d plaintext vs %d ciphertext"
                   % (len(p2c), len(c2p)))
    return out


def collect(project, cfg, date_stamp):
    """Gather every fact the release depends on."""
    app_dir = os.path.join(project, cfg["app_build_dir"])
    comb_dir = os.path.join(project, cfg["combine_build_dir"])

    app_elf = pick_one(app_dir, ".elf")
    comb_elf = pick_one(comb_dir, ".elf")
    app_srec = pick_one(app_dir, ".srec", os.path.splitext(os.path.basename(app_elf))[0])
    comb_srec = pick_one(comb_dir, ".srec", os.path.splitext(os.path.basename(comb_elf))[0])

    app_mem = parse_srec(app_srec)
    comb_mem = parse_srec(comb_srec)

    fw_addr = elf_symbol(app_elf, "FW_VER")
    if fw_addr is None:
        raise Fail("symbol FW_VER not found in %s" % app_elf)
    comb_fw_addr = elf_symbol(comb_elf, "FW_VER")

    pad = as_int(cfg["pad_byte"])
    app_ver_bytes = read_mem(app_mem, fw_addr, 5, pad)
    bl_ver_bytes = read_mem(comb_mem, as_int(cfg["bl_ver_addr"]), 5, pad)
    comb_ver_bytes = (read_mem(comb_mem, comb_fw_addr, 5, pad)
                      if comb_fw_addr is not None else None)

    ini = cipher_hdr = None
    want_hdr = cfg.get("cipher_header")
    if want_hdr:
        cipher_hdr = want_hdr if os.path.isabs(want_hdr) else os.path.join(project, want_hdr)
        if not os.path.exists(cipher_hdr):
            raise Fail("cipher_header not found: %s" % cipher_hdr)
    for root, dirs, files in os.walk(project):
        if ini is None and "parameter.ini" in files:
            ini = os.path.join(root, "parameter.ini")
        if cipher_hdr is None and "AES_function.h" in files:
            cipher_hdr = os.path.join(root, "AES_function.h")
        if ini and cipher_hdr:
            break
    # Projects do not normally ship the maker tool's source, so fall back to the
    # copy kept with this skill. A project-local header still wins, so a product
    # with different key material only has to drop its own header in.
    cipher_from = "project"
    if cipher_hdr is None:
        bundled = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "keys", "AES_function.h")
        if os.path.exists(bundled):
            cipher_hdr, cipher_from = bundled, "skill"
    groups = parse_parameter_ini(ini)

    # the raw app image, exactly the .bin the maker tool consumes; its *length*
    # matters, so never hand on a padded copy
    base = as_int(cfg["app_base_addr"])
    try:
        app_bin_path = pick_one(app_dir, ".bin",
                                os.path.splitext(os.path.basename(app_elf))[0])
        app_image = open(app_bin_path, "rb").read()
    except Fail:
        app_bin_path = None
        top = max(a for a in app_mem if a >= base)
        app_image = read_mem(app_mem, base, top - base + 1, pad)

    if cfg["ex_info"] == "default":
        ex_name = groups.get("B", {}).get("FF", "V1.0")
    else:
        ex_name = groups.get("B", {}).get(str(as_int(cfg["ex_info"])), str(cfg["ex_info"]))

    app_ver = version_string(app_ver_bytes)
    bl_ver = version_string(bl_ver_bytes)

    return {
        "app_elf": app_elf, "comb_elf": comb_elf,
        "app_srec": app_srec, "comb_srec": comb_srec,
        "app_mem": app_mem, "comb_mem": comb_mem,
        "fw_addr": fw_addr, "comb_fw_addr": comb_fw_addr,
        "app_ver_bytes": app_ver_bytes, "comb_ver_bytes": comb_ver_bytes,
        "bl_ver_bytes": bl_ver_bytes,
        "app_ver": app_ver, "bl_ver": bl_ver, "ex_name": ex_name,
        "parameter_ini": ini, "cipher_header": cipher_hdr,
        "cipher_from": cipher_from,
        "newest_source": newest_source(project, cfg),
        "app_bin_path": app_bin_path, "app_image": app_image,
        "name_04": "%s-%s_withchecksum.04" % (app_ver, ex_name),
        "name_srec": "[%s][a]%s[b]%s.srec" % (date_stamp, app_ver, bl_ver),
    }


def consistency_checks(info, cfg):
    """Return a list of (level, message). 'error' blocks the release."""
    out = []
    pad = as_int(cfg["pad_byte"])

    if info["comb_ver_bytes"] is None:
        out.append(("warn", "Combine ELF has no FW_VER symbol; cannot confirm "
                            "the Combine image holds this app build."))
    elif info["comb_ver_bytes"] != info["app_ver_bytes"]:
        out.append(("error",
                    "Combine image holds a DIFFERENT app build: %s (Combine) vs "
                    "%s (Debug). The .04 and the .srec would ship different "
                    "firmware. Rebuild Combine from the current sources."
                    % (version_string(info["comb_ver_bytes"]), info["app_ver"])))

    # The Combine app region should byte-match the app-only build.
    base = as_int(cfg["app_base_addr"])
    diff = sum(1 for a, b in info["app_mem"].items()
               if a >= base and info["comb_mem"].get(a, b) != b)
    if diff:
        out.append(("error", "%d bytes of the app region differ between the "
                             "Debug and Combine images." % diff))

    if set(info["bl_ver_bytes"]) == {pad}:
        out.append(("error", "no bootloader found at %s in the Combine image "
                             "(reads all 0x%02X)." % (cfg["bl_ver_addr"], pad)))

    size = as_int(cfg["image_size"])
    top = max(a for a in info["app_mem"] if a >= base)
    if top - base >= size:
        out.append(("error", "app image ends at 0x%X, past the 0x%X .04 window."
                    % (top, base + size)))

    # Sources edited after the images were built.
    #
    # Checks 1 and 2 already catch the usual case, because rebuilding only one
    # configuration makes the two disagree. What they cannot see is both being
    # stale together: edit a source, rebuild neither, and the pair stays
    # perfectly consistent while shipping the previous firmware.
    ns = info["newest_source"]
    if ns:
        src_path, src_m = ns
        for label, artefact in (("app", info["app_bin_path"] or info["app_srec"]),
                                ("Combine", info["comb_srec"])):
            if artefact and os.path.getmtime(artefact) < src_m:
                out.append((
                    "error",
                    "%s was edited %s, after the %s image was built (%s). Rebuild "
                    "before releasing, or the release ships the previous firmware."
                    % (os.path.basename(src_path),
                       _dt.datetime.fromtimestamp(src_m).strftime("%Y-%m-%d %H:%M"),
                       label,
                       _dt.datetime.fromtimestamp(os.path.getmtime(artefact))
                       .strftime("%Y-%m-%d %H:%M"))))

    # Flash security, read out of the image actually being shipped.
    #
    # A bench bootloader (FSEC 0xFE) leaves the delivered board readable, and
    # nothing else here would show it: the filenames, sizes and versions are
    # identical either way. Read it from the Combine srec rather than from the
    # bootloader .bin on disk, because the srec is what ships and the .bin can
    # have been swapped since Combine was linked.
    fsec_addr = as_int(cfg["fsec_addr"])
    fsec_expect = as_int(cfg["fsec_expect"])
    if fsec_addr not in info["comb_mem"]:
        # Absent would read back as the pad byte, which is 0xFF -- exactly the
        # value that passes. Never let a missing address count as secured.
        out.append(("error", "FSEC 0x%X is not present in the Combine image, so "
                             "flash security cannot be confirmed." % fsec_addr))
    else:
        fsec = info["comb_mem"][fsec_addr]
        if fsec != fsec_expect:
            out.append(("error",
                        "flash security FSEC 0x%X is 0x%02X, expected 0x%02X. "
                        "0xFE is the bench setting and leaves the delivered board "
                        "readable. Run the production bootloader task, then "
                        "rebuild Combine -- switching touches the linker script, "
                        "so the rebuild is not optional."
                        % (fsec_addr, fsec, fsec_expect)))
    return out


# ------------------------------------------------------------------ main ----
def main(argv=None):
    # The console default on these machines is cp950, and the release folder,
    # the shipped documents and now the notes summary are all Chinese. Without
    # this they print as mojibake -- which is not merely ugly here: the lines
    # being mangled are the filenames the operator is meant to check before
    # agreeing to write them.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="S32DS project dir (contains Debug/ and Combine/)")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    ap.add_argument("--date", help="date stamp YYMMDD (default: today)")
    ap.add_argument("--verify-against", metavar="FILE",
                    help="byte-compare the generated .04 against a reference")
    ap.add_argument("--from-04", metavar="FILE",
                    help="use this GUI-produced .04 instead of generating one; "
                         "it is validated against the build before being filed")
    ap.add_argument("--build", action="store_true",
                    help="build both configurations first, then package")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace an existing release folder whose contents differ")
    ap.add_argument("--no-manifest", action="store_true",
                    help="skip the manifest.json release record")
    ap.add_argument("--no-notes", action="store_true",
                    help="skip RELEASE_NOTES.md and CHANGELOG.md")
    ap.add_argument("--no-tag", action="store_true",
                    help="do not create the v<app_ver> tag")
    ap.add_argument("--notes-from", metavar="REV",
                    help="start the notes range here instead of at the previous "
                         "release tag")
    ap.add_argument("--force", action="store_true", help="package despite errors")
    args = ap.parse_args(argv)

    project = os.path.abspath(args.project)
    if not os.path.isdir(project):
        raise Fail("no such project directory: %s" % project)

    cfg, cfg_path = load_config(project)
    date_stamp = args.date or _dt.date.today().strftime("%y%m%d")
    if not re.fullmatch(r"\d{6}", date_stamp):
        raise Fail("--date must be YYMMDD, got %r" % date_stamp)

    if args.build:
        run_make(project, cfg, cfg["app_build_dir"])
        run_make(project, cfg, cfg["combine_build_dir"])
        print()

    info = collect(project, cfg, date_stamp)

    subdir = (cfg.get("release_subdir") or "").format(
        app_ver=info["app_ver"], bl_ver=info["bl_ver"], date=date_stamp)
    outdir = os.path.join(project, cfg["release_dir"], subdir) if subdir \
        else os.path.join(project, cfg["release_dir"])
    extras, extras_missing = resolve_extras(
        cfg.get("extra_files") or [], project,
        {"app_ver": info["app_ver"], "bl_ver": info["bl_ver"], "date": date_stamp})

    print("project        : %s" % project)
    print("config         : %s" % (cfg_path or "(built-in defaults)"))
    print("parameter.ini  : %s" % (info["parameter_ini"] or "(not found, using defaults)"))
    print("cipher header  : %s%s"
          % (info["cipher_header"] or "(not found -- .04 needs --from-04)",
             "  [bundled with skill]" if info["cipher_from"] == "skill" else
             "  [from project]" if info["cipher_header"] else ""))
    print("app image      : %s (%d bytes)"
          % (os.path.relpath(info["app_bin_path"], project) if info["app_bin_path"]
             else "reconstructed from srec", len(info["app_image"])))
    print("app  srec      : %s" % os.path.relpath(info["app_srec"], project))
    print("combine srec   : %s" % os.path.relpath(info["comb_srec"], project))
    print("FW_VER @ 0x%08X = %s  -> %s"
          % (info["fw_addr"], info["app_ver_bytes"].hex(" "), info["app_ver"]))
    print("BL_VER @ %s = %s  -> %s"
          % (cfg["bl_ver_addr"], info["bl_ver_bytes"].hex(" "), info["bl_ver"]))
    print("ex_info        : %s" % info["ex_name"])
    _fa = as_int(cfg["fsec_addr"])
    print("FSEC @ %s   = %s"
          % (cfg["fsec_addr"],
             ("0x%02X" % info["comb_mem"][_fa]) if _fa in info["comb_mem"]
             else "absent from image"))
    print()
    print("would write into %s%s:"
          % (os.path.relpath(outdir, project).replace("\\", "/"),
             "" if os.path.isdir(outdir) else "   (new folder)"))
    print("  %s" % info["name_04"])
    print("  %s" % info["name_srec"])
    for src in extras:
        print("  %s" % os.path.basename(src))
    if cfg.get("release_notes") and not args.no_notes:
        print("  RELEASE_NOTES.md")
    print()

    if (cfg.get("release_notes") and not args.no_notes) or \
       (cfg.get("tag_release") and not args.no_tag):
        for line in notes_plan(project, cfg, info, args, date_stamp)[0]:
            print(line)
        print()

    problems = consistency_checks(info, cfg)
    for pat, why in extras_missing:
        problems.append(("error", "document to ship is missing: %s (%s)" % (pat, why)))
    if "extra_files" not in cfg:
        problems.append(("error",
                         "no documents to ship are set for this project: list its test "
                         "instructions in \"extra_files\" of %s (each customer has its own, "
                         "so there is no default; [] ships none on purpose)"
                         % os.path.join(project, "release.json")))

    # An already-delivered version must not be replaced without saying so.
    if os.path.isdir(outdir) and not args.overwrite:
        clashes = []
        for name in [info["name_04"], info["name_srec"]] + [os.path.basename(e) for e in extras]:
            p = os.path.join(outdir, name)
            if os.path.exists(p):
                clashes.append(name)
        if clashes:
            problems.append((
                "error",
                "release folder %s already exists and holds %d of the files "
                "(%s). If that version has been delivered, releasing over it "
                "replaces what was shipped. Re-run with --overwrite to replace "
                "it deliberately."
                % (os.path.basename(outdir), len(clashes), ", ".join(clashes[:3]))))
    for level, msg in problems:
        print("%s: %s" % (level.upper(), msg))
    errors = [p for p in problems if p[0] == "error"]
    if not problems:
        print("consistency checks: all passed")
    print()

    if errors and not args.force:
        print("REFUSING to package: %d blocking problem(s). Fix them, or re-run "
              "with --force if you know better." % len(errors))
        return 2
    if args.check:
        print("--check given: nothing written.")
        return 0

    # ---- obtain the .04 -------------------------------------------------
    size = as_int(cfg["image_size"])
    image = info["app_image"]
    cipher = None
    if info["cipher_header"]:
        cipher = fs32k_cipher.from_header(info["cipher_header"])

    if cipher is not None:
        payload = fs32k_cipher.make_04(image, cipher,
                                       buff_size=as_int(cfg["buff_size"]),
                                       tail_blocks=as_int(cfg["tail_blocks"]))
        if len(payload) != size + 8:
            print("WARNING: .04 is %d bytes, expected %d for image_size %s"
                  % (len(payload), size + 8, cfg["image_size"]))
        if args.from_04:
            supplied = open(args.from_04, "rb").read()
            if supplied == payload:
                print("cross-check: generated .04 is byte-identical to %s"
                      % os.path.basename(args.from_04))
            else:
                print("ERROR: generated .04 differs from %s" % args.from_04)
                if not args.force:
                    return 4
    elif args.from_04:
        payload = open(args.from_04, "rb").read()
        padded = image + bytes(max(0, size - len(image)))
        bad = validate_04(payload, padded[:size], size)
        for m in bad:
            print("ERROR: %s" % m)
        if bad and not args.force:
            print("\nREFUSING to package: the supplied .04 does not match this build.")
            return 4
        print("supplied .04 validated against this build (checksum + block "
              "structure): %s" % os.path.basename(args.from_04))
    else:
        raise Fail(
            "cannot produce the .04: no AES_function.h found, neither under the "
            "project nor at the skill's keys/AES_function.h.\n"
            "  Restore the skill's bundled copy, point \"cipher_header\" in %s "
            "at a header,\n"
            "  or pass --from-04 <file> with one made by the GUI tool and it "
            "will be validated, renamed and filed.\n"
            "See reference/04-format.md in the skill."
            % os.path.join(project, "release.json"))

    if args.verify_against:
        ref = open(args.verify_against, "rb").read()
        if ref == payload:
            print("verify: byte-identical to %s" % args.verify_against)
        else:
            n = min(len(ref), len(payload))
            first = next((i for i in range(n) if ref[i] != payload[i]), n)
            print("verify: MISMATCH vs %s (len %d vs %d, first diff at 0x%X)"
                  % (args.verify_against, len(ref), len(payload), first))
            if not args.force:
                return 3

    os.makedirs(outdir, exist_ok=True)
    p04 = os.path.join(outdir, info["name_04"])
    psrec = os.path.join(outdir, info["name_srec"])
    with open(p04, "wb") as fh:
        fh.write(payload)
    shutil.copy2(info["comb_srec"], psrec)

    written = [("%s" % info["name_04"], p04, "generated payload", payload),
               ("%s" % info["name_srec"], psrec, info["comb_srec"], None)]
    for src in extras:
        dst = os.path.join(outdir, os.path.basename(src))
        shutil.copy2(src, dst)
        written.append((os.path.basename(src), dst, src, None))

    # ---- the Cyclone .SAP, made by hand and dropped in here ---------------
    sap_name = (cfg.get("sap_name") or "").format(app_ver=info["app_ver"],
                                                  bl_ver=info["bl_ver"],
                                                  date=date_stamp)
    sap_recipe = None
    if sap_name:
        sap_path = os.path.join(outdir, sap_name)
        cyclone_cfg = os.path.join(outdir, "Cyclone_Config.cfg")

        if cfg.get("sap_auto") and not os.path.exists(sap_path):
            made, why = generate_sap(outdir, cfg, info, psrec, sap_name, None)
            if made:
                print("  %s: generated" % sap_name)
                sap_recipe = sap_provenance(cfg, psrec, sap_name, True)
                # The config was a build input, not a deliverable: it holds this
                # machine's absolute paths and would go stale the moment the
                # folder is copied. The recipe lives in the manifest instead.
                if os.path.exists(cyclone_cfg):
                    os.remove(cyclone_cfg)
            else:
                print("WARNING: could not generate the .SAP: %s" % why)

        if not os.path.exists(sap_path) and not os.path.exists(cyclone_cfg):
            # No image, so a human has to make one -- give them the recipe.
            write_cyclone_config(cyclone_cfg, cfg, info, psrec, sap_name)

        if os.path.exists(sap_path):
            if sap_recipe is None:
                sap_recipe = sap_provenance(cfg, psrec, sap_name, False)
            # A .SAP older than the .srec was built from a previous image: the
            # folder then holds two files that disagree, and nothing about the
            # names says so.
            if os.path.getmtime(sap_path) < os.path.getmtime(psrec):
                print("WARNING: %s is older than the .srec beside it (%s vs %s). "
                      "Remake it in CreateImage.exe from the .srec in this folder, "
                      "or it programs the previous firmware."
                      % (sap_name,
                         _dt.datetime.fromtimestamp(os.path.getmtime(sap_path))
                         .strftime("%Y-%m-%d %H:%M"),
                         _dt.datetime.fromtimestamp(os.path.getmtime(psrec))
                         .strftime("%Y-%m-%d %H:%M")))
            written.append((sap_name, sap_path, None, None))
        else:
            msg = ("%s is not in the release folder. Open CreateImage.exe, load "
                   "%s and save the image under that name -- the config pins the "
                   "algorithm, source and description."
                   % (sap_name, os.path.basename(cyclone_cfg)))
            if cfg.get("sap_required"):
                print("ERROR: %s" % msg)
                if not args.force:
                    return 6
            else:
                print("NOTE: %s" % msg)

    manifest_path = None
    if cfg.get("manifest") and not args.no_manifest:
        manifest_path, note = write_manifest(project, cfg, info, outdir, written,
                                             sap_recipe)
        if note:
            print("manifest: %s" % note)

    print("wrote into %s" % outdir)
    for label, path, _, _ in written:
        print("  %-46s %9d bytes" % (label, os.path.getsize(path)))
    if manifest_path:
        print("  %-46s %9d bytes"
              % (os.path.basename(manifest_path), os.path.getsize(manifest_path)))

    # ---- verify what landed on disk -------------------------------------
    print()
    print("verifying against sources:")
    rows, bad = verify_written(written)
    for ok, label, src_name, digest in rows:
        mark = "--" if ok is None else ("OK" if ok else "FAIL")
        print("  %-4s %-46s sha256 %s..  <- %s"
              % (mark, label, digest[:16], src_name))
    if bad:
        print("\n%d file(s) do NOT match their source -- the release is not "
              "trustworthy. Investigate before shipping." % bad)
        return 5
    checked = sum(1 for ok, _, _, _ in rows if ok is not None)
    recorded = len(rows) - checked
    print("\n%d file(s) verified identical to source%s."
          % (checked,
             "; %d recorded only (no source to compare)" % recorded if recorded else ""))

    # Last, and only on a release that verified: documenting and tagging a set
    # of files that failed their own hash check would put a version number on
    # something nobody should ship.
    write_release_docs(project, cfg, info, outdir, args, date_stamp)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as exc:
        sys.stderr.write("error: %s\n" % exc)
        sys.exit(1)
