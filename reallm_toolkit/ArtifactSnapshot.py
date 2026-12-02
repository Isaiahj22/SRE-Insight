"""End-state evidence complements raw program-change events."""
from ExperimentLogger import record

def read_artifacts(program):
    artifacts = []
    it=program.getFunctionManager().getFunctions(True)
    while it.hasNext():
        fn=it.next()
        variables=[]
        for v in fn.getAllVariables():
            variables.append(dict(storage=str(v.getVariableStorage()),name=str(v.getName()),
                                  datatype=str(v.getDataType()),first_use=int(v.getFirstUseOffset())))
        artifacts.append(dict(entry=str(fn.getEntryPoint()),name=str(fn.getName()),
                       comment=str(fn.getComment() or ''),variables=variables))
    return artifacts

def capture(program, session, phase):
    try:
        artifacts = read_artifacts(program)
        record('artifact_snapshot', **session, phase=phase, artifacts=artifacts)
    except Exception as exc:
        record('tracking_error', **session, channel='snapshot_'+phase, error=repr(exc))

def diff_artifacts(before, after):
    """Detect observable function-artifact changes, not exact user actions."""
    a={f['entry']:f for f in before}; b={f['entry']:f for f in after}
    for entry in sorted(a.keys() & b.keys()):
        old,new=a[entry],b[entry]
        for field,kind in [('name','function_rename'),('comment','function_comment')]:
            if old[field]!=new[field]:
                yield dict(artifact_kind=kind,function_entry=entry,old_value=old[field],new_value=new[field])
        def variables(f):
            groups={}
            for v in f['variables']:
                key=(v['storage'],v['first_use'])
                groups.setdefault(key,[]).append(v)
            return {k:vs[0] for k,vs in groups.items() if len(vs)==1}
        av,bv=variables(old),variables(new)
        for key in sorted(av.keys() & bv.keys()):
            if av[key]['name']!=bv[key]['name']:
                yield dict(artifact_kind='variable_rename',function_entry=entry,storage=key[0],first_use=key[1],old_value=av[key]['name'],new_value=bv[key]['name'])
        for key in sorted(bv.keys()-av.keys()):
            yield dict(artifact_kind='variable_addition',function_entry=entry,storage=key[0],first_use=key[1],old_value='',new_value=bv[key]['name'])
        for key in sorted(av.keys()-bv.keys()):
            yield dict(artifact_kind='variable_removal',function_entry=entry,storage=key[0],first_use=key[1],old_value=av[key]['name'],new_value='')
