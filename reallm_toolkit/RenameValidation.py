"""Validate model variable-rename proposals before any participant prompt or edit."""
import json
import re

IDENTIFIER = r'^[A-Za-z_][A-Za-z0-9_]{0,63}$'

def variable_schema(names):
    return {
        'type':'object',
        'properties':{'renames':{
            'type':'object',
            'properties':{name:{'type':'string','pattern':IDENTIFIER} for name in names},
            'additionalProperties':False,
            'maxProperties':5,
        }},
        'required':['renames'],
        'additionalProperties':False,
    }

def _unique_object(pairs):
    data={}
    for key,value in pairs:
        if key in data:
            raise ValueError('Duplicate JSON key: '+key)
        data[key]=value
    return data

def parse_variable_renames(text, names, occupied=None):
    """Return valid changed proposals plus a flag for one known legacy alias.

    Invalid responses must not be interpreted as a human rejection.
    An empty object under the expected key is a valid abstention.
    """
    try:
        obj=json.loads(text,object_pairs_hook=_unique_object)
    except (TypeError,ValueError) as exc:
        raise ValueError('Invalid rename JSON: '+str(exc)) from exc
    if not isinstance(obj,dict) or set(obj) not in ({'renames'},{'key_renames'}):
        raise ValueError('Expected exactly one object key: renames.')
    normalized='key_renames' in obj
    mapping=obj['key_renames' if normalized else 'renames']
    if not isinstance(mapping,dict) or len(mapping)>5:
        raise ValueError('Expected at most five old-name to new-name mappings.')
    names=set(names)
    occupied=set(occupied if occupied is not None else names)
    proposed=[]
    targets=set()
    for old,new in mapping.items():
        if old not in names:
            raise ValueError('Unknown or ambiguous source variable: '+old)
        if not isinstance(new,str) or re.fullmatch(IDENTIFIER,new) is None:
            raise ValueError('Invalid suggested identifier for '+old)
        if old==new:
            continue
        if new in occupied or new in targets:
            raise ValueError('Name collision: '+new)
        targets.add(new)
        proposed.append((old,new))
    return proposed,normalized
