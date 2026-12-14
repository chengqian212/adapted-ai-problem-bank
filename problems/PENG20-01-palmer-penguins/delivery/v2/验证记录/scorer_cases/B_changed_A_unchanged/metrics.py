"""Standalone standard-library judge. Never extracts or executes player files."""
import csv
import io
import json
from pathlib import Path
import stat
import sys
import zipfile

CLASSES = ('Adelie', 'Chinstrap', 'Gentoo')
MAX_ARCHIVE = 131072
MAX_MEMBER = 65536
MEMBERS = {'val':'submission_val.csv', 'test':'submission_test.csv'}


class InvalidSubmission(ValueError):
    pass


def parse_table(payload):
    try:
        reader = csv.reader(io.StringIO(payload.decode('utf-8-sig'), newline=''), strict=True)
        if next(reader, None) != ['sample_id', 'species']:
            raise InvalidSubmission('CSV header must be sample_id,species in that order.')
        records = {}
        for row in reader:
            if len(row) != 2:
                raise InvalidSubmission('Every CSV row must contain exactly two fields.')
            key, label = row
            if not key or key.strip() != key:
                raise InvalidSubmission('Sample IDs must be non-empty and have no outer whitespace.')
            if key in records:
                raise InvalidSubmission('Duplicate sample ID.')
            if label not in CLASSES:
                raise InvalidSubmission('Species must be Adelie, Chinstrap, or Gentoo.')
            records[key] = label
        if not records:
            raise InvalidSubmission('CSV contains no prediction rows.')
        return records
    except (UnicodeError, csv.Error):
        raise InvalidSubmission('CSV must be valid UTF-8 and well-formed.') from None


def load_labels(path):
    labels = parse_table(path.read_bytes())
    if len(labels) != 17 or set(labels.values()) != set(CLASSES):
        raise ValueError('Invalid official labels')
    return labels


def read_submission(path):
    if not path.is_file():
        raise InvalidSubmission('submission.zip is missing.')
    if path.stat().st_size > MAX_ARCHIVE:
        raise InvalidSubmission('Archive exceeds 128 KiB.')
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if len(members) != 2 or {i.filename for i in members} != set(MEMBERS.values()):
                raise InvalidSubmission('ZIP root must contain exactly submission_val.csv and submission_test.csv.')
            for info in members:
                if info.is_dir() or stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG):
                    raise InvalidSubmission('ZIP members must be regular files.')
                if info.flag_bits & 1:
                    raise InvalidSubmission('Encrypted ZIP members are not accepted.')
                if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise InvalidSubmission('ZIP compression must be stored or deflated.')
                if info.file_size > MAX_MEMBER:
                    raise InvalidSubmission('Each CSV must not exceed 64 KiB.')
            predictions = {}
            for board, name in MEMBERS.items():
                with archive.open(name) as stream:
                    payload = stream.read(MAX_MEMBER + 1)
                if len(payload) > MAX_MEMBER:
                    raise InvalidSubmission('Each CSV must not exceed 64 KiB.')
                predictions[board] = parse_table(payload)
        return predictions
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError):
        raise InvalidSubmission('Invalid or unsupported ZIP archive.') from None


def calculate(labels, predictions):
    if set(labels) != set(predictions):
        raise InvalidSubmission('Prediction IDs must exactly cover the official IDs for that board.')
    scores = []
    for label in CLASSES:
        tp = sum(labels[k] == label and predictions[k] == label for k in labels)
        fp = sum(labels[k] != label and predictions[k] == label for k in labels)
        fn = sum(labels[k] == label and predictions[k] != label for k in labels)
        denom = 2 * tp + fp + fn
        scores.append(2 * tp / denom if denom else 0.0)
    return float(sum(scores) / len(CLASSES))


def result(score_a=0.0, score_b=0.0, status=False, message='Scoring failed.'):
    return {'status':status, 'score':{'public_a':score_a, 'public_detail':{'MacroF1':score_a},
            'private_b':score_b, 'private_detail':{'MacroF1':score_b}}, 'msg':message}


def main():
    # Check official answers before accessing the player-controlled ZIP.
    try:
        labels = {board:load_labels(Path(f'{board}_labels.csv')) for board in MEMBERS}
        if not set(labels['val']).isdisjoint(labels['test']):
            raise ValueError('Official boards overlap')
    except Exception:
        outcome = result(message='Official scoring data is unavailable or invalid; contact organizer.')
    else:
        try:
            predictions = read_submission(Path('submission.zip'))
            score_a = calculate(labels['val'], predictions['val'])
            score_b = calculate(labels['test'], predictions['test'])
            outcome = result(score_a, score_b, True, 'Success! Independent A and B boards.')
        except InvalidSubmission as exc:
            outcome = result(message=str(exc))
        except Exception:
            outcome = result(message='Submission could not be processed.')
    Path('score.json').write_text(json.dumps(outcome, ensure_ascii=False, allow_nan=False, indent=2),
                                  encoding='utf-8')
    return 0 if outcome['status'] else 1


if __name__ == '__main__':
    sys.exit(main())
