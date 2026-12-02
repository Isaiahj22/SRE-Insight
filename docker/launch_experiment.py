"""Initialize one assigned project, then launch PyGhidra with the program open."""
import hashlib
import os
from pathlib import Path
import subprocess
import threading
import time
import traceback

HOME = Path.home()
PROJECTS = HOME / "project"
MARKER = PROJECTS / "Experiment.gpr"
INSTALL = Path(os.environ.get("GHIDRA_INSTALL_DIR", "/opt/ghidra"))

def prepare_project(projects, binary, expected_hash, install, companion=None):
    """Preserve existing analyst work. Never overwrite or re-import an existing project."""
    with binary.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual.lower() != expected_hash.lower():
        raise RuntimeError(f"Assigned binary hash mismatch: {actual}")
    binaries = [binary]
    if companion is not None:
        other, other_hash = companion
        with other.open("rb") as f:
            actual_other = hashlib.file_digest(f, "sha256").hexdigest()
        if actual_other.lower() != other_hash.lower():
            raise RuntimeError(f"Companion binary hash mismatch: {actual_other}")
        binaries.append(other)
    projects.mkdir(parents=True, exist_ok=True)
    markers = sorted(projects.glob("*.gpr"))
    if len(markers) > 1:
        raise RuntimeError("Multiple existing projects; choose one manually. No files modified.")
    if markers:
        marker = markers[0]
        if not marker.with_suffix(".rep").is_dir():
            raise RuntimeError(f"Existing project is incomplete: {marker}")
        print(f"Preserving existing project: {marker}", flush=True)
        return marker
    if list(projects.glob("*.rep")):
        raise RuntimeError("Existing project directory without marker; recover manually.")
    marker = projects / "Experiment.gpr"
    print("Importing and analyzing " + ", ".join(b.name for b in binaries) + " before participant timing starts...", flush=True)
    subprocess.run([str(install/"support"/"analyzeHeadless"), str(projects),
                    marker.stem, "-import", *map(str, binaries),
                    "-log", str(projects/"setup-analysis.log")], check=True)
    if not marker.is_file() or not marker.with_suffix(".rep").is_dir():
        raise RuntimeError("Headless analysis did not produce a complete project.")
    return marker

def open_program_when_ready(marker, binary_name, companion_name=None):
    """Wait for the normal GUI project manager; use its standard tool-launch API."""
    try:
        import jpype
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if jpype.isJVMStarted():
                try:
                    from ghidra.framework import Application
                    if Application.isInitialized():
                        from ghidra.framework.main import AppInfo
                        project = AppInfo.getActiveProject()
                        if project is not None:
                            actual = Path(str(project.getProjectLocator().getMarkerFile().getAbsolutePath()))
                            if actual == marker:
                                break
                except (ImportError, RuntimeError, jpype.JException):
                    pass
            time.sleep(0.5)
        else:
            print("AUTO-OPEN: project not ready; use File > Open Project if needed.", flush=True)
            return
        from java.util import Collections
        from javax.swing import SwingUtilities
        def show():
            try:
                active = AppInfo.getActiveProject()
                if active is None or Path(str(active.getProjectLocator().getMarkerFile().getAbsolutePath())) != marker:
                    raise RuntimeError("Active project changed during startup.")
                file = active.getProjectData().getRootFolder().getFile(binary_name)
                if file is None:
                    raise RuntimeError(f"Assigned program {binary_name} missing; inspect setup-analysis.log.")
                if companion_name is not None and active.getProjectData().getRootFolder().getFile(companion_name) is None:
                    print(f"AUTO-OPEN: {companion_name} missing from existing project; use a fresh prepared run for both challenges.", flush=True)
                services = active.getToolServices()
                tool = None
                for existing in services.getRunningTools():
                    if any(str(f.getPathname()) == str(file.getPathname()) for f in existing.getDomainFiles()):
                        tool = existing
                        break
                if tool is None:
                    tool = services.launchDefaultTool(Collections.singletonList(file))
                if tool is None:
                    raise RuntimeError("CodeBrowser launch failed; double-click the assigned program.")
                tool.toFront()
                try:
                    from reallm_toolbar import install_toolbar
                    install_toolbar(tool)
                except Exception:
                    traceback.print_exc()
                    print("REaLLM toolbar unavailable; use Window > Script Manager.", flush=True)
                try:
                    provider = tool.getComponentProvider("Script Manager")
                    if provider is not None:
                        tool.showComponentProvider(provider, True)
                except Exception as exc:
                    print(f"Open Window > Script Manager manually: {exc}", flush=True)
                print(f"AUTO-OPEN: {binary_name} ready. Verify analysis is complete, then start the session.", flush=True)
            except Exception:
                traceback.print_exc()
        SwingUtilities.invokeLater(jpype.JProxy("java.lang.Runnable", dict(run=show)))
    except Exception:
        traceback.print_exc()
        print("AUTO-OPEN: use the normal Ghidra project window; no experimental session started.", flush=True)

def main():
    if os.environ.get("REALLM_ASSIGNED_CONDITION") not in ("assisted", "unassisted"):
        raise RuntimeError("Unsupported session condition. Prepare a fresh assisted or unassisted run.")
    name = os.environ["REALLM_ASSIGNED_BINARY"]
    if name not in {"warmup", "rpc.out", "secrets.out"}:
        raise RuntimeError("Unexpected assigned challenge name.")
    companion = None
    companion_hash = os.environ.get("REALLM_COMPANION_SHA256", "")
    if name != "warmup" and companion_hash:
        companion_name = "secrets.out" if name == "rpc.out" else "rpc.out"
        companion = (Path("/challenge")/companion_name, companion_hash)
    marker = prepare_project(PROJECTS, Path("/challenge")/name,
                             os.environ["REALLM_EXPECTED_SHA256"], INSTALL, companion)
    from pyghidra.launcher import GuiPyGhidraLauncher
    launcher = GuiPyGhidraLauncher(install_dir=INSTALL)
    launcher.args = [str(marker)]
    threading.Thread(target=open_program_when_ready, args=(marker,name,companion[0].name if companion else None),
                     daemon=True, name="reallm-auto-open").start()
    launcher.start()

if __name__ == "__main__":
    main()
