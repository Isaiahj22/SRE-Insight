"""Create session-specific answer drafts and extract only the answer for scoring."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import UUID

TITLE = "REaLLM STUDY - PARTICIPANT WRITEUP"
ANSWER_MARKER = "================ YOUR WRITEUP ================"
INSTRUCTIONS = (
    "Explain your understanding of the assigned challenge and how you would solve it.",
    "Describe relevant program behavior, reasoning, and evidence from your analysis.",
    "If your solution is incomplete, describe what you established and what remains uncertain.",
    "Use your own words. Do not include your real name or other personal information.",
    "The analysis session has ended. Write from your understanding and existing notes;",
    "do not perform additional analysis or use AI while completing this writeup.",
    "Save this file before running SubmitWriteup in Ghidra.",
)

def _single_line(value):
    return " ".join(str(value).splitlines())

def header(session):
    return "\n".join((
        TITLE,
        "",
        f"Participant ID: {_single_line(session['participant_id'])}",
        f"Session ID: {UUID(str(session['session_id']))}",
        f"Challenge: {_single_line(session['program'])}",
        "",
        "Instructions:",
        *("- " + line for line in INSTRUCTIONS),
        "",
        "Leave the header unchanged. Write below the divider.",
        ANSWER_MARKER,
        "",
    ))

def draft_path(sid, root=None):
    sid = str(UUID(str(sid)))
    if root is None:
        root = (Path.home()/"project" if os.environ.get("REALLM_RUN_ID")
                else Path.home()/"reallm_logs"/"drafts")
    return Path(root)/f"writeup-{sid}.txt"

def create_draft(session, root=None):
    path = draft_path(session["session_id"], root)
    path.parent.mkdir(parents=True, exist_ok=True)
    # If reopening the same draft, preserve anything the participant wrote.
    try:
        with path.open("x", encoding="utf-8", newline="\n") as f:
            f.write(header(session) + "\n")
    except FileExistsError:
        pass
    return path

def extract_answer(content, session, *, require_template=False):
    if require_template or content.startswith(TITLE):
        expected = header(session)
        if not content.startswith(expected):
            raise ValueError("Writeup header does not match this session. Restore the original header or select the correct file.")
        answer = content[len(expected):].strip()
    else:
        # Older/plain submissions remain supported.
        answer = content.strip()
    if not answer:
        raise ValueError("Writeup is empty. Write your response below the divider, save it, and submit again.")
    return answer + "\n"

def open_editor(path):
    """Open the text editor non-blocking; return False when unavailable."""
    path = str(Path(path).resolve())
    if os.name == "nt":
        os.startfile(path)
        return True
    if sys.platform == "darwin":
        command = ["open", path]
    elif shutil.which("mousepad"):
        command = ["mousepad", path]
    elif shutil.which("xdg-open"):
        command = ["xdg-open", path]
    else:
        return False
    subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True
