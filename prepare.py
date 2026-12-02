"""Prepare an isolated assigned run containing the research challenge project."""
import argparse
import hashlib
import json
import re
import secrets
import shutil
import string
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHALLENGES = {
    "warmup": ("infrastructure/reallm-dojo/challenge0/warmup", "challenge0"),
    "secrets": ("challenges/secrets/secrets.out", "challenge1"),
    "rpc": ("challenges/rpc/rpc.out", "challenge2"),
}
def safe(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise argparse.ArgumentTypeError("Use letters, digits, underscores and hyphens only (max 64).")
    return value
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--run-id", required=True, type=safe)
    ap.add_argument("--participant", required=True, type=safe)
    ap.add_argument("--challenge", required=True, choices=CHALLENGES)
    ap.add_argument("--condition", required=True, choices=["assisted","unassisted"])
    ap.add_argument("--backend", choices=["host","container"], default="host")
    ap.add_argument("--port", type=int, default=6080)
    a = ap.parse_args()
    if not 1024 <= a.port <= 65535:
        ap.error("Choose a port from 1024 through 65535.")
    run_id = a.run_id.lower()
    run = ROOT / "experiment_data" / run_id
    env = ROOT / "runs" / (run_id + ".env")
    if run.exists() or env.exists():
        ap.error("Run already exists, choose a fresh run ID. No files overwritten.")
    relative, dojo = CHALLENGES[a.challenge]
    source = a.repo / relative
    description = a.repo / "infrastructure/reallm-dojo" / dojo / "DESCRIPTION.md"
    if not source.is_file() or not description.is_file():
        ap.error("Original binary or DESCRIPTION.md not found. Check --repo.")
    sha = digest(source)
    # The study project contains both original binaries; warmup stays separate.
    companion = None
    companion_sha = ""
    if a.challenge != "warmup":
        other = "secrets" if a.challenge == "rpc" else "rpc"
        companion = a.repo / CHALLENGES[other][0]
        if not companion.is_file():
            ap.error(f"Companion challenge binary not found: {companion}. Check --repo.")
        companion_sha = digest(companion)
    try:
        revision = subprocess.check_output(["git","-C",str(a.repo),"rev-parse","HEAD"],stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "unknown"
    password = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(8))
    fields = {
        "RUN_ID": run_id, "PARTICIPANT": a.participant, "CHALLENGE": source.name,
        "CONDITION": a.condition, "NOVNC_PORT": str(a.port), "VNC_PASSWORD": password,
        "BINARY_SHA256": sha, "COMPANION_BINARY_SHA256": companion_sha, "REALLM_OLLAMA_URL":
            ("http://127.0.0.1:1/api/chat" if a.condition == "unassisted" else
             "http://host.docker.internal:11434/api/chat" if a.backend == "host" else
             "http://ollama:11434/api/chat"),
    }
    for d in ("logs","project","challenge"):
        (run / d).mkdir(parents=True, exist_ok=False)
    shutil.copy2(source, run / "challenge" / source.name)
    if companion is not None:
        shutil.copy2(companion, run / "challenge" / companion.name)
    shutil.copy2(description, run / "challenge" / "DESCRIPTION.md")
    manifest = {k:v for k,v in fields.items() if k != "VNC_PASSWORD"}
    project_binaries = {source.name: sha}
    if companion is not None:
        project_binaries[companion.name] = companion_sha
    manifest.update(project_binaries=project_binaries, created_at=datetime.now(timezone.utc).isoformat(), repo_revision=revision,
                    backend=a.backend, ghidra_version="12.2", toolkit_version="0.5.4-docker7",
                    model="qwen3.5:4b" if a.condition != "unassisted" else None)
    (run/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    env.parent.mkdir(exist_ok=True)
    with env.open("x",encoding="utf-8") as f:
        f.write("".join(k+"="+v+"\n" for k,v in fields.items()))
    cmd = f"docker compose {'-f compose.yml -f compose.ollama.yml ' if a.backend == 'container' and a.condition != 'unassisted' else ''}--env-file runs/{run_id}.env -p reallm-{run_id}"
    print("Prepared:",run)
    print("Project binaries:", ", ".join(project_binaries))
    print("Assigned SHA256:",sha)
    print("Start:",cmd+" up --build -d")
    print("Browser:",f"http://localhost:{a.port}/vnc.html?autoconnect=true&resize=scale")
    print("VNC password:",password)
    print("Stop after export:",cmd+" down")
if __name__ == "__main__":
    main()
