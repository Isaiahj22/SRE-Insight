import json
from pathlib import Path

DEFAULT = Path(__file__).with_name('evaluation_dataset.json')

def load(path):
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(data, list) or not data:
        raise ValueError('Dataset must be a nonempty JSON array.')
    seen = set()
    for row in data:
        for key in ('id','program','address','question','ground_truth','correct_annotation','incorrect_annotation'):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError('Missing or invalid field: ' + key)
        if row['id'] in seen:
            raise ValueError('Duplicate case ID: ' + row['id'])
        seen.add(row['id'])
        for key in ('correct_annotation','incorrect_annotation'):
            if '*/' in row[key]:
                raise ValueError('Annotation cannot contain a comment terminator.')
    return data
