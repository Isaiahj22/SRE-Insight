"""Consent-gated, tool-local instrumentation. No keyboard, screenshots or cursor coordinates."""
import sys
import time
import threading
import jpype
from java.awt import AWTEvent, Toolkit, KeyboardFocusManager
from java.awt.event import MouseEvent, AWTEventListener, ActionListener
from javax.swing import SwingUtilities, Timer
from ghidra.app.events import ProgramLocationPluginEvent
from ghidra.app.services import ProgramManager, CodeViewerService
from ghidra.framework.plugintool.util import PluginEventListener
from ghidra.framework.model import DomainObjectListener
from ghidra.program.model.symbol import SymbolType, Symbol
from ghidra.program.util import ProgramEvent, ProgramChangeRecord
from collections import Counter
from java.util import ArrayList
from ArtifactSnapshot import read_artifacts, diff_artifacts
from ExperimentLogger import record

KEY = '_reallm_v05_tracker'
TRACKED_EVENTS = ('SYMBOL_RENAMED','SYMBOL_ADDED','COMMENT_CHANGED','FUNCTION_CHANGED',
                  'FUNCTION_BODY_CHANGED','SYMBOL_DATA_CHANGED','SYMBOL_REMOVED')
EVENT_IDS = {int(getattr(ProgramEvent, k).getId()): k for k in TRACKED_EVENTS}

def get_tracker():
    return getattr(sys, KEY, None)

def edt(fn):
    if SwingUtilities.isEventDispatchThread():
        return fn()
    result = []
    errors = []
    def run():
        try: result.append(fn())
        except BaseException as e: errors.append(e)
    SwingUtilities.invokeAndWait(jpype.JProxy('java.lang.Runnable', dict(run=run)))
    if errors: raise errors[0]
    return result[0]

class Tracker:
    def __init__(self, tool, program, session):
        self.tool, self.program, self.session = tool, program, dict(session)
        self.manager = tool.getService(ProgramManager.class_)
        self.viewer = tool.getService(CodeViewerService.class_)
        if not self.manager or not self.viewer:
            raise RuntimeError('Code Browser program/listing services unavailable.')
        self.frame = tool.getToolFrame()
        self.lock = threading.RLock()
        self.running = False
        self.entry = self.name = None
        self.visit_start = None
        self.last_location = None
        self.last_function = None
        self.other_program_name = None
        self.mouse = jpype.JProxy(AWTEventListener, dict(eventDispatched=self.on_mouse))
        self.locations = jpype.JProxy(PluginEventListener, dict(eventSent=self.on_location))
        self.changes = jpype.JProxy(DomainObjectListener, dict(domainObjectChanged=self.on_changes))
        # Ghidra may retain listeners weakly; retain the actual Java proxy
        # in a Java collection for the entire consented session.
        self.java_listener_refs = ArrayList()
        self.java_listener_refs.add(self.changes)
        self.tick_proxy = jpype.JProxy(ActionListener, dict(actionPerformed=self.tick))
        self.timer = Timer(250, self.tick_proxy)
        self.installed = []
        self.failures = set()
        self.change_batches = 0
        self.change_types = Counter()
        self.change_queue = None
        self.initial_modification = int(program.getModificationNumber())
        self.last_snapshot_modification = self.initial_modification
        self.last_snapshot_at = 0.0
        self.snapshot_count = 0
        self.snapshot_changes = 0
        self.artifacts = read_artifacts(program)

    def emit(self, event, **fields):
        record(event, **self.session, **fields)

    def failure(self, kind, exc):
        if kind not in self.failures:
            self.failures.add(kind)
            self.emit('tracking_error', channel=kind, error=repr(exc))

    def focused(self):
        # Main window only; discard modal dialogs, other programs, and detached windows.
        return (self.manager.getCurrentProgram() == self.program and
                KeyboardFocusManager.getCurrentKeyboardFocusManager().getActiveWindow() == self.frame)

    def set_visit(self, entry, name):
        if entry == self.entry: return
        now = time.monotonic()
        if self.entry is not None:
            seconds = now - self.visit_start
            self.emit('function_dwell', function_entry=self.entry, function_name=self.name,
                      dwell_seconds=round(seconds, 3), qualifies_visit=seconds > 1.0)
        self.entry, self.name = entry, name
        self.visit_start = now if entry is not None else None

    def update(self, location):
        if location is None or location.getProgram() != self.program:
            self.set_visit(None, None)
            return
        addr = location.getAddress()
        fn = self.program.getFunctionManager().getFunctionContaining(addr) if addr else None
        entry = str(fn.getEntryPoint()) if fn else None
        name = str(fn.getName()) if fn else None
        self.last_location = location
        if entry is not None and entry != self.last_function:
            self.emit('function_transition', function_entry=entry, function_name=name,
                      previous_entry=self.last_function, address=str(addr))
            self.last_function = entry
        elif entry is None:
            self.last_function = None
        self.set_visit(entry, name)

    def on_location(self, event):
        if not self.running: return
        try:
            if isinstance(event, ProgramLocationPluginEvent) and event.getProgram() == self.program:
                with self.lock:
                    self.last_location = event.getLocation()
                    if self.focused(): self.update(self.last_location)
                    else: self.set_visit(None, None)
        except Exception as exc:
            self.failure('navigation', exc)

    def tick(self, event=None):
        if not self.running: return
        try:
            with self.lock:
                if self.program.isClosed() or not self.frame.isDisplayable():
                    self.stop('program_or_tool_closed')
                    return
                self.sample_artifacts()
                current = self.manager.getCurrentProgram()
                other = str(current.getName()) if current is not None and current != self.program else None
                if other is not None and other != self.other_program_name:
                    self.emit('off_assignment_program', viewed_program=other)
                self.other_program_name = other
                if not self.focused():
                    self.set_visit(None, None)
                    if self.manager.getCurrentProgram() != self.program:
                        self.last_location = None
                        self.last_function = None
                else:
                    # Use the service to initialize/recover; event stream handles navigation.
                    self.update(self.last_location or self.viewer.getCurrentLocation())
        except Exception as exc:
            self.failure('navigation', exc)

    def on_mouse(self, event):
        if not self.running: return
        try:
            if event.getID() != MouseEvent.MOUSE_CLICKED or not self.focused(): return
            component = event.getComponent()
            if component is None or SwingUtilities.getWindowAncestor(component) != self.frame: return
            self.emit('ghidra_click', button=int(event.getButton()),
                      function_entry=self.entry or '')
        except Exception as exc:
            self.failure('click', exc)

    def on_changes(self, event):
        if not self.running: return
        try:
            self.change_batches += 1
            for i in range(event.numRecords()):
                item = event.getChangeRecord(i)
                event_type = item.getEventType()
                event_id = int(event_type.getId())
                kind = EVENT_IDS.get(event_id)
                # Record every raw event type ID, including events we do not classify.
                self.change_types[kind or str(event_type)] += 1
                if not kind: continue
                fields = {'change_type':kind, 'event_id':event_id}
                # JPype may expose the declared Java base type instead of the runtime subtype.
                if ProgramChangeRecord.class_.isInstance(item):
                    item = jpype.JObject(item, ProgramChangeRecord)
                    fields['address'] = str(item.getStart() or '')
                    if kind.startswith('SYMBOL_'):
                        # Some notifications put the Symbol in old/new rather than affected object.
                        candidates=[('affected',item.getObject())]
                        if kind=='SYMBOL_ADDED': candidates.append(('new_value',item.getNewValue()))
                        elif kind=='SYMBOL_REMOVED': candidates.append(('old_value',item.getOldValue()))
                        for source,obj in candidates:
                            if obj is None or not Symbol.class_.isInstance(obj): continue
                            obj = jpype.JObject(obj, Symbol)
                            typ = obj.getSymbolType()
                            fields['symbol_type'] = next((label for label in ('FUNCTION','LOCAL_VAR','PARAMETER','LABEL','GLOBAL_VAR')
                                if typ == getattr(SymbolType,label)),str(typ))
                            fields['symbol_id'] = str(obj.getID())
                            fields['symbol_name'] = str(obj.getName())
                            fields['symbol_resolution'] = source
                            break
                        else:
                            fields['symbol_resolution']='unclassified'
                if kind in ('SYMBOL_RENAMED','COMMENT_CHANGED'):
                    fields['old_value'] = str(item.getOldValue() or '')
                    fields['new_value'] = str(item.getNewValue() or '')
                self.emit('program_change', **fields)
        except Exception as exc:
            self.failure('edit', exc)

    def sample_artifacts(self, force=False):
        if not self.running: return
        now=time.monotonic()
        if not force and now-self.last_snapshot_at < 1.0: return
        self.last_snapshot_at=now
        try:
            modification=int(self.program.getModificationNumber())
            if modification==self.last_snapshot_modification: return
            # Do not measure intermediate transaction state.
            if self.program.getCurrentTransactionInfo() is not None: return
            after=read_artifacts(self.program)
            for fields in diff_artifacts(self.artifacts,after):
                self.emit('artifact_observed_change', **fields, method='snapshot_delta')
                self.snapshot_changes+=1
            self.artifacts=after
            self.last_snapshot_modification=modification
            self.snapshot_count+=1
        except Exception as exc:
            self.failure('artifact_poll',exc)

    def flush_changes(self):
        if self.change_queue is not None:
            self.program.flushPrivateEventQueue(self.change_queue)

    def diagnostics(self):
        return dict(db_callback_batches=self.change_batches,
                    db_raw_records=sum(self.change_types.values()),
                    db_raw_event_types=dict(self.change_types),
                    modification_delta=int(self.program.getModificationNumber())-self.initial_modification,
                    domain_events_enabled=bool(self.program.isSendingEvents()),
                    snapshot_scans=self.snapshot_count,
                    snapshot_changes=self.snapshot_changes)

    def start(self):
        try:
            self.tool.addListenerForAllPluginEvents(self.locations)
            self.installed.append('locations')
            self.change_queue = self.program.createPrivateEventQueue(self.changes, 100)
            self.installed.append('changes')
            Toolkit.getDefaultToolkit().addAWTEventListener(self.mouse, AWTEvent.MOUSE_EVENT_MASK)
            self.installed.append('mouse')
            self.running = True
            self.emit('tracking_start', method='ghidra_events_v2', sample_ms=250,
                      scope='main_codebrowser_window')
            self.timer.start()
            self.tick()
        except BaseException:
            self.stop('start_failed')
            raise

    def stop(self, reason):
        with self.lock:
            if not self.running and not self.installed: return
            self.sample_artifacts(force=True)
            self.running = False
            self.timer.stop()
            self.set_visit(None,None)
            for name, action in [
                ('mouse', lambda: Toolkit.getDefaultToolkit().removeAWTEventListener(self.mouse)),
                ('changes', lambda: self.program.removePrivateEventQueue(self.change_queue)),
                ('locations', lambda: self.tool.removeListenerForAllPluginEvents(self.locations))]:
                if name in self.installed:
                    try: action()
                    except Exception as exc: self.failure('detach_'+name, exc)
            self.installed.clear()
            self.java_listener_refs.clear()
            try:
                diagnostics = self.diagnostics()
                self.emit('tracking_diagnostics', **diagnostics)
                if diagnostics['modification_delta'] > 0 and diagnostics['db_raw_records'] == 0:
                    self.failure('edit_no_callbacks', RuntimeError('Program modification number advanced but no DB notifications arrived.'))
                if not diagnostics['domain_events_enabled']:
                    self.failure('edit_disabled', RuntimeError('Domain events are disabled.'))
            except Exception as exc:
                self.failure('edit_diagnostics', exc)
            self.emit('tracking_end', reason=reason)
            if get_tracker() is self: delattr(sys, KEY)

def start_tracking(tool, program, session):
    if get_tracker(): raise RuntimeError('Tracker already active.')
    def install():
        tracker = Tracker(tool, program, session)
        setattr(sys, KEY, tracker)
        try: tracker.start()
        except BaseException:
            if get_tracker() is tracker: delattr(sys,KEY)
            raise
    program.flushEvents()
    edt(install)

def stop_tracking(reason='session_end'):
    tracker = get_tracker()
    if tracker:
        # Flush queued domain changes before detaching (outside EDT).
        try: tracker.flush_changes()
        except Exception as exc: tracker.failure('flush', exc)
        edt(lambda: tracker.stop(reason))
        return True
    return False
