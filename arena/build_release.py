"""Whitelist-only source release and Windows executables; no model calls."""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import shutil
import ssl
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
BUILD = (ROOT / "arena" / "build").resolve()
SOURCE = BUILD / "source"
DIST = ROOT / "arena" / "dist"
WINDOWS = DIST / "windows"


def copy_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def archive(folder, target):
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    forbidden = {".env", "owner.key", "launch.json", "arena.sqlite3", "answers.sqlite3"}
    for p in files:
        if p.name in forbidden or "reference" in p.relative_to(folder).parts:
            raise RuntimeError("Private/reference data in release: " + str(p))
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in files:
            z.write(p, p.relative_to(folder))


def main():
    if BUILD != (ROOT / "arena" / "build").resolve() or not BUILD.is_relative_to(ROOT.resolve()):
        raise RuntimeError("Build directory escaped its explicitly named workspace")
    SOURCE.mkdir(parents=True, exist_ok=True)
    WINDOWS.mkdir(parents=True, exist_ok=True)
    for name in ("bench.py", "requirements.txt", "LICENSE", "NOTICE"):
        copy_file(ROOT / name, SOURCE / name)
    copy_file(ROOT / "data/catalog.json", SOURCE / "data/catalog.json")
    for name in ("__init__.py", "__main__.py", "core.py", "server.py", "agent_client.py", "mcp.py", "README.md"):
        copy_file(ROOT / "arena" / name, SOURCE / "arena" / name)
    for name in ("index.html", "style.css", "app.js"):
        copy_file(ROOT / "arena/web" / name, SOURCE / "arena/web" / name)
    copy_file(ROOT / "arena/Dockerfile", SOURCE / "Dockerfile")
    copy_file(ROOT / "arena/README.md", SOURCE / "README.md")
    upstream = ROOT / ".upstream/embedeval"
    curated = SOURCE / ".upstream/embedeval"
    copy_file(upstream / "LICENSE", curated / "LICENSE")
    # run_checks needs source, metadata and checks. It never needs golden solutions.
    for p in (upstream / "src").rglob("*.py"):
        copy_file(p, curated / p.relative_to(upstream))
    for pattern in ("*.yaml", "*.yml", "*.json", "*.txt", "*.j2"):
        for p in (upstream / "src").rglob(pattern):
            copy_file(p, curated / p.relative_to(upstream))
    for p in (upstream / "cases").glob("*/*/metadata.yaml"):
        copy_file(p, curated / p.relative_to(upstream))
    for p in (upstream / "cases").glob("*/*/checks/*.py"):
        copy_file(p, curated / p.relative_to(upstream))
    for name in ("entry_server.py", "entry_agent.py"):
        copy_file(ROOT / "arena" / name, BUILD / name)

    common = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--console",
              "--noupx", "--log-level", "WARN", "--distpath", str(WINDOWS),
              "--workpath", str(BUILD / "pyinstaller"), "--specpath", str(BUILD),
              "--paths", str(SOURCE)]
    # This Python distribution's SSLContext reads a public trust-policy PEM beside ssl.py.
    # Preserve that policy in the executable instead of weakening certificate validation.
    ssl_policy = Path(ssl.__file__).with_name("codex-rejected-cas.pem")
    if ssl_policy.is_file():
        common += ["--add-data", str(ssl_policy) + ":."]
    commands = [
        common + ["--name", "EmbedEval-Agent", str(BUILD / "entry_agent.py")],
        common + ["--name", "EmbedEval-Server", "--paths", str(curated / "src"),
                  "--add-data", str(SOURCE / "data/catalog.json") + ":data",
                  "--add-data", str(curated) + ":.upstream/embedeval",
                  "--add-data", str(SOURCE / "arena/web") + ":arena/web",
                  "--add-data", str(SOURCE / "arena/agent_client.py") + ":arena",
                  str(BUILD / "entry_server.py")],
    ]
    for i, command in enumerate(commands):
        log = BUILD / ("agent-build.log" if i == 0 else "server-build.log")
        with log.open("w", encoding="utf-8") as stream:
            result = subprocess.run(command, cwd=SOURCE, stdout=stream, stderr=subprocess.STDOUT,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            print(log.read_text(encoding="utf-8", errors="replace")[-7000:])
            raise RuntimeError("Executable build failed: " + str(log))
        print("Built " + ("agent" if i == 0 else "server"), flush=True)
    for name in ("LICENSE", "NOTICE"):
        copy_file(ROOT / name, WINDOWS / name)
    copy_file(ROOT / "arena/README.md", WINDOWS / "README.md")
    copy_file(ROOT / "docs/grader-limitations.md", SOURCE / "docs/grader-limitations.md")
    copy_file(ROOT / "docs/grader-limitations.md", WINDOWS / "docs/grader-limitations.md")
    license_sections = []
    for package in ("pydantic", "pydantic-core", "PyYAML", "annotated-types", "typing-extensions", "typing-inspection", "pyinstaller"):
        distribution = importlib.metadata.distribution(package)
        for path in distribution.files or []:
            if (".dist-info/" in str(path) or package == "pyinstaller") and any(word in Path(path).name.lower() for word in ("license", "copying")):
                located = Path(distribution.locate_file(path))
                if located.is_file() and located.stat().st_size < 200_000:
                    license_sections.append(package + " " + distribution.version + " / " + Path(path).name + "\n" + located.read_text(encoding="utf-8", errors="replace"))
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        license_sections.append("Python runtime\n" + python_license.read_text(encoding="utf-8", errors="replace"))
    (WINDOWS / "THIRD_PARTY_LICENSES.txt").write_text("\n\n".join(license_sections), encoding="utf-8")
    (WINDOWS / "启动评测台.cmd").write_bytes(
        b'@echo off\r\ncd /d "%~dp0"\r\nEmbedEval-Server.exe serve\r\nif errorlevel 1 pause\r\n')
    artifacts = []
    for directory, filename in [(WINDOWS, "EmbedEval-Arena-0.1.0-Windows-x64.zip"), (SOURCE, "EmbedEval-Arena-0.1.0-source.zip")]:
        target = DIST / filename
        archive(directory, target)
        artifacts.append({"file": filename, "size": target.stat().st_size, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    manifest = {"version": "0.1.0", "cases": 614, "modelCalls": 0, "includesReferenceAnswers": False,
                "includesUserCredentials": False, "pyinstaller": importlib.metadata.version("pyinstaller"),
                "artifacts": artifacts}
    (DIST / "release-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
