"""Manual, version-pinned Windows client-field recovery. Default: read-only inspect.

No downloads, account/token reads, model calls, process termination or scheduled tasks.
Only exact original/patched SHA-256 pairs below are accepted for write operations.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile


OLD = b"ineligible"
NEW = b"inexigible"
BUILDS = [
    {"version": "2.39.0", "size": 223221400, "count": 30,
     "original": "967e455eb334c50c37c213663dd805c78ddbf530f46c47c3ab16931541927f7c",
     "patched": "e021a56e4faba0f102de7272b9f73b13ffa67238264360d8929e141676fe22d5"},
    {"version": "2.38.0", "size": 219926168, "count": 28,
     "original": "4faa9277c25164c81036012c6aa1c8ebfa49e1aa482f51a0ba64cd5ef0bf9fd4",
     "patched": "d39afcdb589f1b0c1673bae7c8a02769c76b34f855077b3eba03b20682ccd11d"},
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identify(data):
    value = digest(data)
    for build in BUILDS:
        if len(data) == build["size"]:
            for state in ("original", "patched"):
                if value == build[state]:
                    return build, state
    return None, "unknown"


def require_known(data):
    build, state = identify(data)
    if build is None:
        raise ValueError("未知构建：完整SHA-256不在已验证名单中，拒绝修改。不要只按版本号或匹配次数套用。")
    return build, state


def inspect(server):
    data = Path(server).read_bytes()
    build, state = identify(data)
    return {"action": "inspect", "modified": False, "state": state,
            "version": build["version"] if build else None, "size": len(data), "sha256": digest(data),
            "ineligibleCount": data.count(OLD), "inexigibleCount": data.count(NEW)}


def paths(base, build):
    directory = Path(base).resolve() / build["version"]
    return directory, directory / ("language_server.original-" + build["version"] + ".exe"), directory / ("language_server.prepared-" + build["version"] + ".exe")


def distinct_target(server, original, prepared):
    if Path(server).resolve() in (original.resolve(), prepared.resolve()):
        raise ValueError("目标文件不能与备份或准备好的副本是同一个文件。")


def preserve_file(path, data, expected):
    if path.exists():
        if digest(path.read_bytes()) != expected:
            raise ValueError("备份目录已有不同内容，拒绝覆盖：" + path.name)
        return
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if digest(path.read_bytes()) != expected:
        raise RuntimeError("副本写入校验失败：" + path.name)


def prepare(server, backup_dir):
    server = Path(server).resolve()
    data = server.read_bytes()
    build, state = require_known(data)
    if state != "original":
        raise ValueError("当前已是已知修改版；本步骤只从原版创建备份，不会反向生成所谓原始备份。")
    if data.count(OLD) != build["count"] or data.count(NEW):
        raise ValueError("字段匹配情况与已验证构建不一致。")
    changed = data.replace(OLD, NEW)
    if len(changed) != len(data) or digest(changed) != build["patched"]:
        raise ValueError("准备副本的大小或完整SHA-256不匹配。")
    directory, original, prepared = paths(backup_dir, build)
    distinct_target(server, original, prepared)
    directory.mkdir(parents=True, exist_ok=True)
    preserve_file(original, data, build["original"])
    preserve_file(prepared, changed, build["patched"])
    report = {"action": "prepare", "version": build["version"], "installedFileModified": False,
              "size": build["size"], "replacements": build["count"],
              "originalSha256": build["original"], "preparedSha256": build["patched"]}
    (directory / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def ensure_idle(server):
    if os.name != "nt":
        raise RuntimeError("Apply/Restore 只支持Windows；其他系统仅可Inspect/Prepare副本。")
    server = Path(server).resolve()
    frontend = server.parent.parent.parent / "Antigravity.exe" if server.parent.name.lower() == "bin" and server.parent.parent.name.lower() == "resources" else None
    env = os.environ.copy()
    env["AG_RECOVERY_TARGET"] = str(server)
    env["AG_RECOVERY_FRONTEND"] = str(frontend) if frontend else ""
    command = "$ErrorActionPreference='Stop'; $targets=@($env:AG_RECOVERY_TARGET); if($env:AG_RECOVERY_FRONTEND){$targets+=$env:AG_RECOVERY_FRONTEND}; Get-CimInstance Win32_Process -Filter \"Name='Antigravity.exe' OR Name='language_server.exe'\" | Where-Object {$_.ExecutablePath -and $targets -contains $_.ExecutablePath} | ForEach-Object {$_.ProcessId}"
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                            capture_output=True, text=True, env=env, timeout=20,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise RuntimeError("无法确认程序已退出，拒绝替换；请手动检查后重试。")
    if result.stdout.strip():
        raise RuntimeError("所选安装的反重力或语言服务仍在运行；请保存工作并手动退出。本脚本不会结束进程。")


def replace_verified(server, data, before_hash, after_hash):
    server = Path(server).resolve()
    if digest(data) != after_hash:
        raise ValueError("写入内容的校验值不匹配。")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=str(server.parent), prefix=server.name + ".recovery-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if digest(temporary.read_bytes()) != after_hash:
            raise RuntimeError("暂存文件校验失败，安装文件未替换。")
        if digest(server.read_bytes()) != before_hash:
            raise RuntimeError("目标在操作期间发生变化，拒绝覆盖新版本。")
        os.replace(str(temporary), str(server))
        temporary = None
        if digest(server.read_bytes()) != after_hash:
            raise RuntimeError("替换后校验失败，请保留原始备份并停止继续操作。")
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()  # Only the exact temporary file created by this call.


def change(server, backup_dir, restore=False):
    server = Path(server).resolve()
    build, state = require_known(server.read_bytes())
    destination_state = "original" if restore else "patched"
    if state == destination_state:
        return {"action": "restore" if restore else "apply", "version": build["version"], "modified": False, "state": state}
    _, original, prepared = paths(backup_dir, build)
    distinct_target(server, original, prepared)
    if not original.is_file() or digest(original.read_bytes()) != build["original"]:
        raise ValueError("缺少完整校验通过的同版本原始备份，拒绝修改。")
    chosen = original if restore else prepared
    if not chosen.is_file():
        raise ValueError("请先执行Prepare，创建并核对副本。")
    data = chosen.read_bytes()
    if digest(data) != build[destination_state]:
        raise ValueError("备份或准备副本的完整SHA-256不匹配。")
    ensure_idle(server)
    replace_verified(server, data, build[state], build[destination_state])
    return {"action": "restore" if restore else "apply", "version": build["version"],
            "modified": True, "state": destination_state, "sha256": build[destination_state]}


def main(argv=None):
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local")))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="inspect", choices=("inspect", "prepare", "apply", "restore"))
    parser.add_argument("--server", type=Path, default=base / "Programs/antigravity/resources/bin/language_server.exe")
    parser.add_argument("--backup-dir", type=Path, default=base / "AntigravityLoginRecovery")
    args = parser.parse_args(argv)
    if args.action == "inspect":
        result = inspect(args.server)
    elif args.action == "prepare":
        result = prepare(args.server, args.backup_dir)
    else:
        result = change(args.server, args.backup_dir, restore=args.action == "restore")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as exc:
        print("操作停止：" + str(exc), file=sys.stderr)
        raise SystemExit(1)
