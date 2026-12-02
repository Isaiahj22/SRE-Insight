"""Add native CodeBrowser actions without changing the experiment scripts.

The toolbar calls the public GhidraScriptService, preserving PyGhidra's normal
script state, threading, prompts, tracking and model restrictions. No private
Script Manager reflection or saved tool configuration is needed.
"""
from dataclasses import dataclass
import os
import traceback

@dataclass(frozen=True)
class Control:
    script: str
    label: str
    icon: str
    group: str
    ai: bool = False

CONTROLS = (
    Control("StartSession.py", "Start session", "▶", "1 Session"),
    Control("EndSession.py", "End session", "■", "1 Session"),
    Control("TrackingStatus.py", "Tracking status", "ST", "1 Session"),
    Control("RecoverSession.py", "Recover interrupted session", "RC", "1 Session"),
    Control("SummarizeFunction.py", "Summarize function", "SU", "2 AI", True),
    Control("RenameFunction.py", "Rename function", "RF", "2 AI", True),
    Control("RenameVariables.py", "Rename variables", "RV", "2 AI", True),
    Control("IdentifySource.py", "Identify source", "ID", "2 AI", True),
    Control("LibraryDocumentation.py", "Library documentation", "LD", "2 AI", True),
    Control("FindVulnerabilities.py", "Find vulnerabilities", "FV", "2 AI", True),
    Control("CustomPrompt.py", "Custom prompt", "QP", "2 AI", True),
    Control("ChatFunction.py", "Chat about function", "CH", "2 AI", True),
    Control("RecordActivity.py", "Record activity", "RA", "3 Data"),
    Control("SubmitWriteup.py", "Submit writeup", "WR", "3 Data"),
    Control("ExportResults.py", "Export results", "EX", "3 Data"),
    Control("SetAnnotationMode.py", "Set annotation mode", "AM", "3 Data"),
)

def available(control, condition):
    return condition in ("assisted", "unassisted") and not (control.ai and condition == "unassisted")

def invoke_script(service, control, condition, listener):
    # Defense in depth; toolkit SessionTracker independently checks the condition.
    if not available(control, condition):
        return False
    service.runScript(control.script, listener)
    return True

def make_icon(control):
    from java.awt import Color, Font, RenderingHints
    from java.awt.image import BufferedImage
    from javax.swing import ImageIcon
    image = BufferedImage(24, 20, BufferedImage.TYPE_INT_ARGB)
    g = image.createGraphics()
    try:
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON)
        palette = {"1 Session": (24, 109, 82), "2 AI": (35, 86, 155), "3 Data": (92, 72, 132)}
        g.setColor(Color(*palette[control.group]))
        g.fillRoundRect(0, 1, 24, 18, 6, 6)
        g.setColor(Color.WHITE)
        g.setFont(Font("SansSerif", Font.BOLD, 11))
        fm = g.getFontMetrics()
        width = fm.stringWidth(control.icon)
        baseline = (20 - fm.getHeight()) // 2 + fm.getAscent()
        g.drawString(control.icon, (24-width)//2, baseline)
    finally:
        g.dispose()
    return ImageIcon(image)

def install_toolbar(tool):
    """Call on Swing EDT after CodeBrowser has opened."""
    import jpype
    from docking.action.builder import ActionBuilder
    from ghidra.app.services import GhidraScriptService
    from ghidra.util.task import TaskListener
    condition = os.environ.get("REALLM_ASSIGNED_CONDITION", "unassisted")
    service = tool.getService(GhidraScriptService.class_)
    if service is None:
        raise RuntimeError("CodeBrowser has no GhidraScriptService.")
    # Public task listener avoids relying on whether the service accepts null.
    listener = jpype.JProxy(TaskListener, dict(taskCompleted=lambda _task: None,
                                              taskCancelled=lambda _task: None))
    installed = 0
    existing = {(str(a.getOwner()),str(a.getName())) for a in tool.getAllActions()}
    for index, control in enumerate(CONTROLS):
        owner = "REaLLM Local"
        if (owner,control.label) in existing:
            installed += 1
            continue
        try:
            def click(_context, item=control):
                try:
                    if not invoke_script(service, item, condition, listener):
                        tool.setStatusInfo("LLM tools disabled during unassisted experiment.")
                except Exception:
                    traceback.print_exc()
                    tool.setStatusInfo("REaLLM script failed; see console.")
            callback = jpype.JProxy("java.util.function.Consumer", dict(accept=click))
            (ActionBuilder(control.label, owner)
             .description(control.label + (" (disabled in unassisted condition)" if not available(control, condition) else ""))
             .toolBarIcon(make_icon(control))
             .toolBarGroup("REaLLM " + control.group, f"{index:02d}")
             .menuPath("REaLLM", control.group[2:], control.label)
             .enabled(available(control, condition))
             .onAction(callback)
             .buildAndInstall(tool))
            installed += 1
        except Exception:
            print(f"REaLLM toolbar: failed to register {control.script}", flush=True)
            traceback.print_exc()
    print(f"REaLLM toolbar: {installed}/{len(CONTROLS)} actions installed; condition={condition}", flush=True)
    return installed
