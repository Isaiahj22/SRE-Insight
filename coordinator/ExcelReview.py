"""Create formatted XLSX companions to lossless CSV exports.

This module runs in the researcher container only; no Excel installation is
needed. Review import reads only approved edit fields and stable identifiers.
"""
import csv
import math
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

REVIEW_FIELDS = {
    'review_responses': ['correctness','error_in_response','matching_writeup_error','writeup_error_evidence','reviewer_notes'],
    'review_suggestions': ['correctness','reviewer_notes'],
    'adjudicated_rubric': [f'checkpoint_{i}' for i in range(1,8)]+['full_solution','misunderstandings','notes'],
}
KEYS = {
    'review_responses':['session_id','interaction_id'],
    'review_suggestions':['session_id','interaction_id','suggestion_index'],
    'adjudicated_rubric':['session_id','rater_id'],
}
LONG = {
    'prompt':84,'response':84,'writeup':76,'proposed_value':84,
    'error_in_response':57,'writeup_error_evidence':57,'reviewer_notes':65,
    'notes':60,'misunderstandings':60,'old_value':55,'new_value':55,
}
ID_FIELDS={'session_id','interaction_id','chat_id','participant_id','rater_id','docker_run_id',
           'address','function_entry','executable_sha256','symbol_id','event_id','timestamp','started_at','ended_at'}
TEXT_FIELDS={'correctness','matching_writeup_error'} | ID_FIELDS
NUMERIC=re.compile(r'^-?(?:\d+|\d+\.\d+)$')
NAVY='233C56'
INPUT='FFF2CE'
ACRONYMS={'id':'ID','llm':'LLM','ai':'AI','db':'DB','sha256':'SHA-256','rpc':'RPC','csv':'CSV','pct':'%','utc':'UTC'}
def header(field):
    return ' '.join(ACRONYMS.get(word,word.capitalize()) for word in field.split('_'))

# Each group repeats identity columns for joining, but no metric is lost.
SESSION_KEYS=['participant_id','program','condition','session_id']
SESSION_GROUPS={
    'Session Overview': 'experience experience_years prior_exposure started_at ended_at session_seconds status writeup_file',
    'Session AI Usage': 'model_assigned annotation_mode_at_start requests responses applied declined no_change no_suggestions checkpoints truncated errors format_errors normalized_responses',
    'Session AI Performance': 'prompt_tokens output_tokens total_response_seconds',
    'Session Navigation': 'clicks function_transitions distinct_functions visits revisits function_dwell_seconds off_assignment_visits unassisted_violation',
    'Session Edit Events': 'comment_change_events function_rename_events variable_rename_events variable_symbol_added_events total_program_change_events',
    'Session Artifact Changes': 'observed_function_rename_changes observed_function_comment_changes observed_variable_rename_changes observed_variable_addition_changes observed_variable_removal_changes net_function_renames net_function_comment_changes net_existing_variable_renames net_variable_additions',
    'Session Tracking Quality': 'tracking_quality tracking_errors artifact_tracking_quality navigation_tracking_quality net_artifact_quality observed_artifact_quality db_callback_batches db_raw_records modification_delta domain_events_enabled snapshot_scans snapshot_changes',
    'Session Reproducibility': 'executable_sha256 toolkit_version docker_run_id',
}

def session_groups(fields):
    keys=[k for k in SESSION_KEYS if k in fields]
    used=set(keys)
    for title,group in SESSION_GROUPS.items():
        cols=[f for f in group.split() if f in fields]
        if cols:
            used.update(cols)
            yield title,keys[:-1]+cols+keys[-1:]
    extra=[f for f in fields if f not in used]
    if extra:yield 'Session Other',keys[:-1]+extra+keys[-1:]


def value_for_excel(field,value):
    if value=='' or value is None:
        return None
    value=str(value)
    if field not in TEXT_FIELDS and field not in LONG and NUMERIC.fullmatch(value):
        # Never convert arbitrary identifier-like strings or lose leading zeros.
        if (value=='0' or not value.lstrip('-').startswith('0') or value.lstrip('-').startswith('0.')) and len(value)<=15:
            return float(value) if '.' in value else int(value)
    value=ILLEGAL_CHARACTERS_RE.sub('\uFFFD',value)
    # Excel cells have a hard 32767-character limit. Original CSV/JSONL stays full.
    if len(value)>32767:
        suffix='\n[Display shortened by Excel; see original CSV/JSONL.]'
        value=value[:32767-len(suffix)]+suffix
    return value

def width(field):
    if field in LONG: return LONG[field]
    if field in ('session_id','interaction_id','chat_id'): return 40
    if field=='executable_sha256': return 48
    if field in ('timestamp','started_at','ended_at'):return 32
    return min(29,max(14,len(field)+3))

def ordered_fields(name,fields):
    if name not in REVIEW_FIELDS:return fields
    leading=['participant_id','task','function','decision','applied','rater_id']
    # Put quick identifiers, the review inputs, and evidence before technical metadata.
    preferred=leading+REVIEW_FIELDS[name]+list(LONG)
    return list(dict.fromkeys([f for f in preferred if f in fields]+fields))

def put_sheet(workbook,path,review_edits=None):
    name=path.stem
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f); fields=ordered_fields(name,list(reader.fieldnames or [])); rows=list(reader)
    if not fields:return
    if review_edits is not None and name in REVIEW_FIELDS:
        keys=KEYS[name]
        index={}
        for edit in review_edits.get(name,[]):
            key=tuple(str(edit[k]) for k in keys)
            if key in index:raise ValueError('Duplicate review key in '+name)
            index[key]=edit
        valid={tuple(row[k] for k in keys) for row in rows}
        if set(index)-valid:raise ValueError('Unrecognized review key in '+name)
        for row in rows:
            edit=index.get(tuple(row[k] for k in keys),{})
            for field in REVIEW_FIELDS[name]:row[field]=edit.get(field,'')
    if name=='session_results':
        for title,cols in session_groups(fields):
            render_table(workbook,title,cols,rows,())
    else:
        render_table(workbook,name,fields,rows,REVIEW_FIELDS.get(name,()))

def render_table(workbook,name,fields,rows,editable):
    sheet=workbook.create_sheet(name[:31])
    sheet.sheet_view.showGridLines=False
    editable=set(editable)
    for j,field in enumerate(fields,1):
        c=sheet.cell(1,j,header(field))
        c.fill=PatternFill('solid',fgColor='996815' if field in editable else NAVY)
        c.font=Font(name='Calibri',size=11,bold=True,color='FFFFFF')
        c.alignment=Alignment(vertical='center',wrap_text=True)
        sheet.column_dimensions[get_column_letter(j)].width=width(field)
    sheet.row_dimensions[1].height=max(32, 15*max(math.ceil(len(header(f))/max(1,width(f)-2)) for f in fields)+8)
    for i,row in enumerate(rows,2):
        lines=1
        for j,field in enumerate(fields,1):
            val=value_for_excel(field,row.get(field,''))
            c=sheet.cell(i,j,val)
            if isinstance(val,str):
                c.data_type='s' # CSV text, never a formula, including leading "="
            c.font=Font(name='Calibri',size=10,color='192B3A')
            c.alignment=Alignment(vertical='top',wrap_text=True)
            c.fill=PatternFill('solid',fgColor=INPUT if field in editable else ('F0F5FA' if i%2==0 else 'FFFFFF'))
            if field in LONG and val:
                lines=max(lines,sum(max(1,math.ceil(len(line)/max(1,width(field)-4))) for line in str(val).splitlines()))
        sheet.row_dimensions[i].height=min(300,max(45 if any(f in LONG for f in fields) else 20,15*lines+10))
    # Styled ranges, not Excel filter tables: no header dropdowns.
    sheet.freeze_panes='C2' if name in ('review_responses','review_suggestions') else ('D2' if name.startswith('Session ') else 'A2')
    sheet.sheet_view.zoomScale=85 if name in REVIEW_FIELDS else 90
    for field,choices in [('correctness','correct,partly_correct,incorrect,unsure'),
                          ('matching_writeup_error','yes,no,unclear,not_applicable')]+[(f,'0,1') for f in [f'checkpoint_{i}' for i in range(1,8)]+['full_solution']]:
        if field not in editable:continue
        col=get_column_letter(fields.index(field)+1)
        dv=DataValidation(type='list',formula1='"'+choices+'"',allow_blank=True)
        dv.showErrorMessage=True;dv.errorTitle='Invalid review value';dv.error='Select a value from the list or leave blank.'
        sheet.add_data_validation(dv);dv.add(f'{col}2:{col}{max(2,len(rows)+1)}')

def build_workbook(folder,destination,review=True,review_edits=None):
    # Save with exclusive creation; never overwrite review edits or existing reports.
    if destination.exists():raise FileExistsError(destination)
    wb=Workbook()
    guide=wb.active;guide.title='START HERE';guide.sheet_view.showGridLines=False
    guide.column_dimensions['A'].width=5;guide.column_dimensions['B'].width=104
    guide['B2']='REaLLM–Ghidra | '+('Research review' if review else 'Research results')
    guide['B2'].font=Font(name='Calibri',size=18,bold=True,color=NAVY)
    guide.row_dimensions[2].height=30
    lines=['Researcher only — contains private prompts and writeups.',
           'Original CSV and JSONL files are the lossless data source. Do not delete or overwrite them.',
           'Columns use readable headers, wrapping and frozen panes without filter dropdowns. Very long text may need the formula bar or original CSV/JSONL.',
           'Session Results are split into focused sheets; match rows using Participant ID, Program, Condition and Session ID.',
           'Text exceeding the Excel cell limit is explicitly shortened in the display only.']
    if review:
        lines += ['Edit only yellow review columns on review_responses, review_suggestions and adjudicated_rubric.',
                  'Use the dropdowns. Blank means unreviewed. IDs and original logged evidence must not be changed.',
                  'Do not distribute this combined workbook to blinded raters; give them separate rubric CSVs and writeups.',
                  'Save and close this workbook, then run report with --xlsx. Without --xlsx the report reads the CSV reviews.',
                  'The report reloads original evidence from CSV/JSONL and imports only the review labels and notes.']
    else:lines+=['This report workbook is a read-only-in-intent summary copy. To update results, edit the snapshot review workbook and generate a new report.']
    for i,line in enumerate(lines,4):
        c=guide.cell(i,2,line);c.alignment=Alignment(wrap_text=True,vertical='center');c.font=Font(name='Calibri',size=11,color=NAVY)
        guide.row_dimensions[i].height=34
    paths=sorted(folder.glob('*.csv'))
    if review:
        order={'review_responses':0,'review_suggestions':1,'adjudicated_rubric':2,'session_results':3}
        paths.sort(key=lambda p:(order.get(p.stem,10),p.name))
        # Independent/blinded rater CSVs are intentionally not included here.
        paths=[p for p in paths if p.stem not in ('R1_rubric','R2_rubric')]
    for path in paths:put_sheet(wb,path,review_edits)
    with destination.open('xb') as f:wb.save(f)
    wb.close()
    return destination

def workbook_reviews(path):
    """Read only approved edits; IDs always read as text; formulas rejected."""
    result={}
    wb=load_workbook(path,read_only=True,data_only=False)
    try:
        for name,edit in REVIEW_FIELDS.items():
            if name not in wb.sheetnames:raise ValueError('Missing worksheet '+name)
            sheet=wb[name]
            it=sheet.iter_rows()
            headers=[c.value for c in next(it)]
            # Accept both legacy machine-field headers and v9 display labels.
            aliases={header(k):k for k in KEYS[name]+edit}
            headers=[aliases.get(h,h) for h in headers]
            required=KEYS[name]+edit
            if len(headers)!=len(set(headers)) or any(k not in headers for k in required):
                raise ValueError('Invalid/missing column headers in '+name)
            index={k:headers.index(k) for k in required}
            rows=[]
            for cells in it:
                if not any(c.value is not None for c in cells):continue
                row={}
                for k,j in index.items():
                    c=cells[j]
                    if c.data_type=='f':raise ValueError(f'Formula in review input {name}:{c.coordinate}')
                    row[k]='' if c.value is None else str(c.value)
                if not all(row[k] for k in KEYS[name]):raise ValueError('Blank review identifier in '+name)
                rows.append(row)
            result[name]=rows
        return result
    finally:wb.close()

def refresh_workbook(folder,destination):
    # Preserve existing review edits and back up the full old workbook.
    # Build beside the original and replace only after successful generation.
    edits=workbook_reviews(destination)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup=destination.with_name(destination.stem+'.backup-'+stamp+'.xlsx')
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        candidate=Path(temp)/destination.name
        build_workbook(folder,candidate,review_edits=edits)
        # Verify the saved file can be read and its review rows remain intact.
        actual=workbook_reviews(candidate)
        for name,rows in edits.items():
            index={tuple(row[k] for k in KEYS[name]):row for row in actual[name]}
            for row in rows:
                key=tuple(row[k] for k in KEYS[name])
                if index.get(key)!=row:raise ValueError('Review data changed during refresh: '+name)
        with destination.open('rb') as source,backup.open('xb') as target:
            shutil.copyfileobj(source,target)
        candidate.replace(destination)
    return destination,backup
