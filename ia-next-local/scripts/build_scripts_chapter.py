"""Writes docs/system-engineering/13-scripts-tests-and-build-records.md from the files themselves: every script with its own
header, every test file with what it says it guards and the names of its tests, and the build records. Run from the
ia-next-local folder: python scripts/build_scripts_chapter.py . The post-commit hook runs it too, so the chapter
follows the repository."""
import ast
import os
import re
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "docs", "system-engineering", "13-scripts-tests-and-build-records.md")   # (2 Dec) engineering record
DASH = chr(0x2014)


def clean(t, cap=420):
    t = " ".join(str(t or "").replace(DASH, ", ").split())
    t = re.sub(r"(?i)\bPP405\b|\bhair[- ]loss\b", "a test subject", t)
    return (t[:cap].rsplit(" ", 1)[0] + " ...") if len(t) > cap else t


def header(path):
    """What a script says about itself: its docstring, else its leading comment lines."""
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""
    if path.endswith(".py"):
        try:
            doc = ast.get_docstring(ast.parse(src))
            if doc:
                return clean(doc.split("\n\n")[0] + " " + " ".join(doc.split("\n\n")[1:2]))
        except SyntaxError:
            pass
    lines = []
    for ln in src.splitlines()[:40]:
        s = ln.strip()
        if s.startswith("#!"):
            continue
        if s.startswith(("#", "//", "<#")) or (lines and s.startswith(("REM", "::"))):
            lines.append(s.lstrip("#/<> ").strip())
        elif lines and not s:
            continue
        elif lines:
            break
    return clean(" ".join(x for x in lines if x))


def tests_of(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError):
        return "", []
    names = [n.name[5:].replace("_", " ") for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    return clean(ast.get_docstring(tree) or "", 300), names


out = ["# Maintenance scripts, the test suite and build records: how the system is built, measured and kept honest", "",
       "## In plain words", "",
       "Besides the app itself, the repository holds helper scripts, a large set of tests and the records of how the system "
       "was built and measured. The scripts start the system, measure models and keep data files fresh. The tests run "
       "without any model and check that each rule of the system still holds. This chapter lists every script and every "
       "test file by name, in the words each file uses to describe itself. It is written by a script from the files, so "
       "it follows the repository.", "",
       "## Where this lives", "",
       "| Folder | What it holds |", "|---|---|",
       "| `scripts/` | Helper scripts run on the host or in the container |",
       "| `tests/` | The offline test suite |",
       "| `plans/` | Dated plans, build logs and the test rig |",
       "| `bakeoffs/`, `regression/` | Records of model comparisons and regression cases |",
       "| `workflows/` | Pinned copies of the picture and video graphs |",
       "| `LOCAL.md`, `PLAN-COMPLETION-2026-11-19.md`, `INFORMATION_ARCHITECTURE.md`, `README.md` | The build log, the audit and completion plan, the page design rules, and the technical guide |", "",
       "## Every script in `scripts/` and what it is for", "",
       "Each script in the `scripts/` folder is listed here with its own description. Scripts ending in `.ps1` run in "
       "Windows PowerShell on the host. Scripts ending in `.sh` run in a POSIX shell. Scripts ending in `.py` run with "
       "Python, most of them inside the app container.", ""]
sdir = os.path.join(ROOT, "scripts")
for n in sorted(os.listdir(sdir)):
    if os.path.isfile(os.path.join(sdir, n)) and n.endswith((".py", ".ps1", ".sh")):
        out.append(f"- `{n}`: {header(os.path.join(sdir, n)) or 'It has no description of its own.'}")
out += ["", "## How the tests are run", "",
        "The tests run offline, with no model call and no network. The rig is "
        "`plans/field-test-2026-11-23/rig/test.ps1`. Native first (6 Dec): it runs `pytest` on the paths given with the "
        "native app's own venv (`D:/IA-Next-Runtimes/ia-next-native/venv`, or the folder in `IA_NEXT_NATIVE_RUNTIME`), "
        "from the `ia-next-local` folder, and exits with pytest's code. With `-Docker` as its first argument it starts a "
        "throwaway container from the image `ia-next-local:0.1` instead, mounting `tests/`, `ia_next/`, `web/`, `docs/`, "
        "`scripts/`, `regression/`, `render/`, `workflows/` and the compose file read-only. Each test gets its own "
        "temporary data folder, so a test that writes data cleans up after itself.", "",
        "## Every test file in `tests/` and what it guards", "",
        "Each test file is listed with what it says it guards and the names of its tests.", ""]
tdir = os.path.join(ROOT, "tests")
total = 0
for n in sorted(os.listdir(tdir)):
    if not (n.startswith("test_") and n.endswith(".py")):
        continue
    doc, names = tests_of(os.path.join(tdir, n))
    total += len(names)
    out += [f"### Test file `{n}`", "",
            f"The test file `{n}` holds {len(names)} tests." + (f" {doc}" if doc else ""), ""]
    if names:
        out += ["Its tests check: " + "; ".join(clean(x, 110) for x in names[:40]) + ("; and more." if len(names) > 40 else "."), ""]
out += ["## Plans and build records in `plans/`", "",
        "The `plans/` folder holds one folder or file per piece of dated work. Each records the research read, the plan "
        "chosen and a build log with what was measured.", ""]
pdir = os.path.join(ROOT, "plans")
for n in sorted(os.listdir(pdir)):
    p = os.path.join(pdir, n)
    if os.path.isdir(p):
        files = sorted(f for f in os.listdir(p) if os.path.isfile(os.path.join(p, f)))[:8]
        out.append(f"- `plans/{n}/`: holds " + (", ".join(f"`{f}`" for f in files) if files else "sub-folders only") + ".")
    else:
        out.append(f"- `plans/{n}`")
for folder in ("bakeoffs", "regression", "workflows"):
    p = os.path.join(ROOT, folder)
    if os.path.isdir(p):
        files = sorted(os.listdir(p))[:14]
        out += ["", f"## Records in `{folder}/`", "", f"The `{folder}/` folder holds: " + ", ".join(f"`{f}`" for f in files) + "."]
out += ["", "## Settings and constants", "",
        "| Name | Value | Where set | What it decides |", "|---|---|---|---|",
        "| Native test venv | `D:/IA-Next-Runtimes/ia-next-native/venv` | `plans/field-test-2026-11-23/rig/test.ps1` | The Python the tests run in by default |",
        "| Test image | `ia-next-local:0.1` | `plans/field-test-2026-11-23/rig/test.ps1` | The image the tests run in with `-Docker` |",
        f"| Tests in the suite | {total} test functions in the files above | `tests/` | What is checked before a change ships |", "",
        "## Known limits and failure handling", "",
        "- The native rig exits with pytest's code; read the output for FAILED either way.",
        "- `test_lanes.py::test_two_writer_jobs_share_the_studio_and_a_third_waits` times threads and can fail under a full native run on a busy machine; it passes run alone.",
        "- This chapter repeats what each file says about itself. A file with no description is listed by name only.",
        "- Tests marked for the paid build are skipped in this build.", "",
        "## Questions this chapter answers", "",
        "- How do I run the tests? With `powershell -NoProfile -File plans/field-test-2026-11-23/rig/test.ps1 tests`, from the `ia-next-local` folder.",
        "- Do the tests call a model? No. They run offline, with model calls replaced by stand-ins.",
        f"- How many tests are there? {total} test functions across the files listed above.",
        "- Which script starts everything? `start_all.ps1` starts Ollama, the picture engine and the containers.",
        "- Which script pulls the models? `pull_models.ps1`.",
        "- Which scripts let scheduled runs see the graphics card? `gpu_probe.ps1`, `keep_awake_for_schedules.ps1` and `register_schedule_helpers.ps1`.",
        "- Which script keeps the guide's Recent changes chapter current? `update_recent_changes.sh`, installed as git hooks by `install_guide_hook.sh`.",
        "- Where are the build logs? In `LOCAL.md` and in the dated folders under `plans/`.",
        "- What is a bake-off? A recorded comparison of models for one job, kept in `bakeoffs/` and made by the `bakeoff_*.py` scripts.", ""]
text = "\n".join(out).replace(DASH, ", ")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8", newline="\n").write(text)
print(os.path.basename(OUT), len(text.split()), "words;", total, "tests")
