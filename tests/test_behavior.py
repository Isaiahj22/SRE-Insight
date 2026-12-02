"""Exercise event callbacks with lightweight doubles; no JVM required."""
import sys,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'reallm_toolkit'))

def setup_imports():
    names=('SYMBOL_RENAMED','SYMBOL_ADDED','COMMENT_CHANGED','FUNCTION_CHANGED','FUNCTION_BODY_CHANGED','SYMBOL_DATA_CHANGED','SYMBOL_REMOVED')
    event_types=types.SimpleNamespace(**{k:types.SimpleNamespace(getId=lambda i=i:i) for i,k in enumerate(names,1)})
    cast_type=types.SimpleNamespace(class_=types.SimpleNamespace(isInstance=lambda _:True))
    modules={
        'jpype':{'JProxy':lambda cls,dict: dict,'JObject':lambda obj,cls:obj},
        'java':{},'java.util':{'ArrayList':list},'java.awt':{'AWTEvent':Mock(),'Toolkit':Mock(),'KeyboardFocusManager':Mock()},
        'java.awt.event':{'MouseEvent':types.SimpleNamespace(MOUSE_CLICKED=500),'AWTEventListener':object,'ActionListener':object},
        'javax':{},'javax.swing':{'SwingUtilities':Mock(),'Timer':Mock()},
        'ghidra':{},'ghidra.app':{},'ghidra.app.events':{'ProgramLocationPluginEvent':object},
        'ghidra.app.services':{'ProgramManager':Mock(),'CodeViewerService':Mock()},
        'ghidra.framework':{},'ghidra.framework.plugintool':{},'ghidra.framework.plugintool.util':{'PluginEventListener':object},
        'ghidra.framework.model':{'DomainObjectListener':object},
        'ghidra.program':{},'ghidra.program.model':{},
        'ghidra.program.util':{'ProgramEvent':event_types,'ProgramChangeRecord':cast_type},
        'ghidra.program.model.symbol':{'Symbol':cast_type,'SymbolType':types.SimpleNamespace(FUNCTION='FUNCTION',LOCAL_VAR='LOCAL_VAR',PARAMETER='PARAMETER',LABEL='LABEL',GLOBAL_VAR='GLOBAL_VAR')}
    }
    for name,attrs in modules.items():
        module=types.ModuleType(name);module.__dict__.update(attrs);sys.modules[name]=module
setup_imports()
import BehaviorMonitor as bm

class BehaviorTests(unittest.TestCase):
    def make(self):
        t=object.__new__(bm.Tracker)
        t.program=Mock();t.program.getFunctionManager().getFunctionContaining.side_effect=lambda a: types.SimpleNamespace(getEntryPoint=lambda:a,getName=lambda:'f_'+a)
        t.entry=t.name=t.visit_start=t.last_function=t.last_location=None
        t.emit=Mock();t.running=True;t.failures=set();t.change_batches=0;t.change_types=Counter()
        return t
    def test_transition_and_visit_threshold(self):
        t=self.make()
        loc=lambda a:types.SimpleNamespace(getProgram=lambda:t.program,getAddress=lambda:a)
        with patch.object(bm.time,'monotonic',side_effect=[0,2,2.5]):
            t.update(loc('100'))
            t.update(loc('200'))
            t.set_visit(None,None)
        events=[(a[0],k) for a,k in t.emit.call_args_list]
        self.assertEqual([e[0] for e in events].count('function_transition'),2)
        dwells=[k for e,k in events if e=='function_dwell']
        self.assertEqual([d['qualifies_visit'] for d in dwells],[True,False])
        self.assertEqual([d['dwell_seconds'] for d in dwells],[2,.5])
    def test_mouse_scope(self):
        t=self.make();t.frame=object();t.focused=lambda:True
        mouse=Mock();mouse.getID.return_value=500;mouse.getButton.return_value=1
        bm.SwingUtilities.getWindowAncestor.return_value=object()
        t.on_mouse(mouse);t.emit.assert_not_called()
        bm.SwingUtilities.getWindowAncestor.return_value=t.frame
        t.on_mouse(mouse);t.emit.assert_called_once()
        t.running=False;t.on_mouse(mouse);self.assertEqual(t.emit.call_count,1)
    def test_edit_classification(self):
        t=self.make();r=Mock();r.getEventType.return_value=types.SimpleNamespace(getId=lambda:1)
        obj=Mock();obj.getSymbolType.return_value='FUNCTION'
        r.getObject.return_value=obj
        e=Mock();e.numRecords.return_value=1;e.getChangeRecord.return_value=r
        t.on_changes(e)
        self.assertEqual(t.emit.call_args.args[0],'program_change')
        self.assertEqual(t.emit.call_args.kwargs['symbol_type'],'FUNCTION')

    def test_unknown_event_diagnostic(self):
        t=self.make();r=Mock();r.getEventType.return_value=types.SimpleNamespace(getId=lambda:999)
        e=Mock();e.numRecords.return_value=1;e.getChangeRecord.return_value=r
        t.on_changes(e)
        self.assertEqual(t.change_batches,1)
        self.assertEqual(sum(t.change_types.values()),1)
        t.emit.assert_not_called()

    def test_snapshot_poll_distinguishes_transactions(self):
        t=self.make()
        t.last_snapshot_at=0;t.last_snapshot_modification=10
        t.snapshot_count=0;t.snapshot_changes=0
        t.artifacts=[dict(entry='100',name='main',comment='',variables=[])]
        t.program.getModificationNumber.return_value=11
        t.program.getCurrentTransactionInfo.return_value=object()
        with patch.object(bm,'read_artifacts',return_value=[dict(entry='100',name='main',comment='test',variables=[])]) as read:
            t.sample_artifacts(force=True);read.assert_not_called()
            t.program.getCurrentTransactionInfo.return_value=None
            t.sample_artifacts(force=True)
            self.assertEqual(t.snapshot_count,1)
            self.assertEqual(t.snapshot_changes,1)
            self.assertEqual(t.emit.call_args.args[0],'artifact_observed_change')
            t.sample_artifacts(force=True)
            self.assertEqual(t.snapshot_changes,1)

    def test_symbol_added_new_value_fallback(self):
        t=self.make();r=Mock();r.getEventType.return_value=types.SimpleNamespace(getId=lambda:2)
        r.getObject.return_value=None
        obj=Mock();obj.getSymbolType.return_value='LOCAL_VAR';r.getNewValue.return_value=obj
        e=Mock();e.numRecords.return_value=1;e.getChangeRecord.return_value=r
        t.on_changes(e)
        self.assertEqual(t.emit.call_args.kwargs['symbol_type'],'LOCAL_VAR')
        self.assertEqual(t.emit.call_args.kwargs['symbol_resolution'],'new_value')
