#!/usr/bin/env python3
"""Read local workbooks as evidence, without evaluating formulas or macros."""
import argparse
import csv
import datetime
import importlib.util
import json
import os
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET

MAX_BYTES = 25 * 1024 * 1024
MAX_EXPANDED_BYTES = 200 * 1024 * 1024
MAX_CELLS = 100000
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


class ReadError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


def dependencies():
    return {'csv_tsv': {'available': True, 'package': 'Python standard library'},
            'xlsx_xlsm': {'available': importlib.util.find_spec('openpyxl') is not None,
                          'package': 'openpyxl', 'automatic_install': False}}


def serial(value):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return repr(value)  # Decimal consumers must not inherit binary arithmetic.
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, datetime.timedelta):
        return str(value.total_seconds())
    if hasattr(value, 'text') or hasattr(value, 'ref'):
        return {'text': getattr(value, 'text', None), 'ref': getattr(value, 'ref', None), 'object_type': type(value).__name__}
    return str(value)


def write_json(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=True, indent=2, allow_nan=False)


def package_metadata(path):
    """Inspect package-local worksheet metadata only, never relationship targets."""
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        with path.open('rb') as f:
            magic = f.read(8)
        if magic == bytes.fromhex('d0cf11e0a1b11ae1'):
            raise ReadError('ENCRYPTED_OR_NON_OOXML', 'OLE container: possibly password-encrypted OOXML or a mislabeled legacy workbook. Export an unencrypted .xlsx or CSV.')
        raise ReadError('CORRUPT_WORKBOOK', 'The file is not a readable OOXML ZIP workbook. Supply an unencrypted valid export.')
    metadata = {}
    with z:
        if sum(i.file_size for i in z.infolist()) > MAX_EXPANDED_BYTES:
            raise ReadError('EXPANDED_SIZE_LIMIT', 'Expanded ZIP content exceeds 200 MiB; split/export the workbook.')
        if any(i.flag_bits & 1 for i in z.infolist()):
            raise ReadError('ENCRYPTED_WORKBOOK', 'Encrypted ZIP entries are unsupported; supply an unencrypted export.')
        for name in z.namelist():
            if not (name.startswith('xl/worksheets/') and name.endswith('.xml')):
                continue
            merges, hidden_rows, hidden_columns = [], [], []
            # Streaming and clearing avoids loading the worksheet XML into memory.
            with z.open(name) as f:
                for _, elem in ET.iterparse(f, events=('end',)):
                    if elem.tag == NS + 'mergeCell':
                        merges.append(elem.attrib.get('ref'))
                    elif elem.tag == NS + 'row' and elem.attrib.get('hidden') in ('1', 'true'):
                        hidden_rows.append(elem.attrib.get('r'))
                    elif elem.tag == NS + 'col' and elem.attrib.get('hidden') in ('1', 'true'):
                        hidden_columns.append({'min': elem.attrib.get('min'), 'max': elem.attrib.get('max')})
                    elem.clear()
            metadata[name] = {'merged_ranges': merges, 'hidden_rows': hidden_rows,
                              'hidden_column_ranges': hidden_columns}
    return metadata


def read_excel(path, sheet, cap, emit):
    if not dependencies()['xlsx_xlsm']['available']:
        raise ReadError('MISSING_DEPENDENCY', 'Missing Python package: openpyxl. No installation attempted. CSV/TSV reading remains available.')
    meta = package_metadata(path)
    import openpyxl
    formulas = cached = None
    try:
        formulas = openpyxl.load_workbook(path, read_only=True, data_only=False, keep_links=False, keep_vba=False)
        cached = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False, keep_vba=False)
        names = formulas.sheetnames
        if sheet is not None and sheet not in names:
            raise ReadError('SHEET_NOT_FOUND', 'Requested sheet does not exist. Available sheets: ' + ', '.join(names))
        inventory, count = [], 0
        for ws in formulas.worksheets:
            entry = {'name': ws.title, 'state': ws.sheet_state, 'selected': sheet is None or sheet == ws.title,
                     'declared_dimensions': ws.calculate_dimension(force=True), 'records_read': 0,
                     'first_position': None, 'last_position': None, 'unread': None}
            key = getattr(ws, '_worksheet_path', None)
            entry['layout_metadata'] = meta.get(key, {'status': 'UNAVAILABLE'})
            inventory.append(entry)
            if not entry['selected']:
                entry.update(status='NOT_SELECTED', unread='Entire sheet excluded by explicit --sheet selection')
                continue
            if count >= cap:
                entry.update(status='TRUNCATED', unread='Entire sheet: global cell limit already reached')
                continue
            cw = cached[ws.title]
            # Ignore possibly understated producer dimensions; stream actual worksheet rows.
            ws.reset_dimensions()
            cw.reset_dimensions()
            entry['status'] = 'READ'
            for row_number, row in enumerate(ws.iter_rows(), 1):
                if count >= cap:
                    entry.update(status='TRUNCATED', unread='From row %s column 1 onward; remaining count unknown' % row_number)
                    break
                # Unknown worksheet width makes missing rows empty tuples after
                # reset_dimensions. Charge at least one scan position per row.
                if not row:
                    count += 1
                    continue
                for col_number, cell in enumerate(row, 1):
                    if count >= cap:
                        entry.update(status='TRUNCATED', unread='From row %s column %s onward; remaining count unknown' % (row_number, col_number))
                        break
                    count += 1
                    # EmptyCell represents gaps. Keep explicit cells, including styled blanks.
                    if not hasattr(cell, 'coordinate'):
                        continue
                    # Avoid per-cell random access (quadratic); cache values aligned below.
                    record = {'sheet': ws.title, 'cell': cell.coordinate, 'row': cell.row, 'column': cell.column,
                              'cell_type': cell.data_type, 'value': serial(cell.value),
                              'python_value_type': type(cell.value).__name__, 'number_format': cell.number_format,
                              'sheet_state': ws.sheet_state}
                    emit(record)
                    entry['records_read'] += 1
                    if entry['first_position'] is None:
                        entry['first_position'] = cell.coordinate
                    entry['last_position'] = cell.coordinate
                if entry['status'] == 'TRUNCATED':
                    break
        known = {s['name'] for s in inventory}
        for name in names:
            if name not in known:
                inventory.append({'name': name, 'status': 'UNSUPPORTED_SHEET_TYPE', 'selected': sheet is None or sheet == name, 'unread': 'Entire non-worksheet sheet', 'records_read': 0})
        # Separate sequential cache pass limited to already emitted cells only.
        return inventory, cached, formulas
    except Exception as exc:
        if formulas is not None:
            formulas.close()
        if cached is not None:
            cached.close()
        if isinstance(exc, ReadError):
            raise
        raise ReadError('CORRUPT_OR_UNREADABLE_WORKBOOK', 'Workbook parsing failed (' + type(exc).__name__ + '); supply a valid unencrypted export.') from exc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check', action='store_true')
    p.add_argument('--input')
    p.add_argument('--output-dir')
    p.add_argument('--sheet')
    p.add_argument('--max-cells', type=int, default=MAX_CELLS, help='Positive cap up to 100000; counts visited worksheet positions (at least one per row) or delimited fields')
    args = p.parse_args()
    if args.check:
        print(json.dumps(dependencies(), indent=2))
        return 0
    try:
        if not args.input or not args.output_dir:
            raise ReadError('ARGUMENT_ERROR', '--input and --output-dir are required unless --check is used.')
        if not 1 <= args.max_cells <= MAX_CELLS:
            raise ReadError('ARGUMENT_ERROR', '--max-cells must be between 1 and 100000.')
        path = Path(args.input).expanduser().resolve(strict=True)
        if not path.is_file():
            raise ReadError('INPUT_ERROR', 'Input must be a local regular file.')
        ext = path.suffix.lower()
        if ext not in ('.xlsx', '.xlsm', '.csv', '.tsv'):
            raise ReadError('UNSUPPORTED', 'Supported: .xlsx, .xlsm, .csv, .tsv. Export .xls/.xlsb to an unencrypted .xlsx or UTF-8 CSV/TSV.')
        if path.stat().st_size > MAX_BYTES:
            raise ReadError('FILE_SIZE_LIMIT', 'Input exceeds 25 MiB; split/export the source.')
        if args.sheet is not None and ext in ('.csv', '.tsv'):
            raise ReadError('ARGUMENT_ERROR', '--sheet is not supported for CSV/TSV.')
        out = Path(args.output_dir).expanduser().absolute()
        if out.exists():
            raise ReadError('OUTPUT_EXISTS', 'Output directory must be new; nothing was overwritten.')
        records = []
        manifest = {'source': {'path': str(path), 'filename': path.name, 'size_bytes': path.stat().st_size},
                    'limits': {'max_file_bytes': MAX_BYTES, 'max_expanded_bytes': MAX_EXPANDED_BYTES, 'max_cells': args.max_cells},
                    'formula_evaluation': 'NOT_EXECUTED', 'external_links': 'NOT_FOLLOWED', 'macros': 'NOT_EXECUTED',
                    'limitations': ['Values are extracted evidence, not verified accounting results.',
                                   'Number formats are preserved, not used to reconstruct numeric identifier leading zeros.',
                                   'Blank cells/fields are distinct from zero. Formula caches are never verified.',
                                   'The Excel cell cap counts visited positions including gaps, with at least one position per row; emitted record count may be lower.',
                                   'No OCR, external-link target inspection, macro execution or formula calculation.']}
        if ext in ('.csv', '.tsv'):
            csv.field_size_limit(MAX_BYTES)
            entry = {'name': path.name, 'selected': True, 'state': 'NOT_APPLICABLE', 'status': 'READ',
                     'records_read': 0, 'last_position': None, 'unread': None}
            with path.open(encoding='utf-8-sig', newline='') as f:
                reader = csv.reader(f, delimiter=',' if ext == '.csv' else '\t', strict=True)
                for row_index, row in enumerate(reader, 1):
                    # Preserve empty records as a record rather than silently dropping blank lines.
                    if not row:
                        row = ['']
                    for col, value in enumerate(row, 1):
                        if len(records) >= args.max_cells:
                            entry.update(status='TRUNCATED', unread='From record %s field %s onward; remaining count unknown' % (row_index, col))
                            break
                        record = {'sheet': None, 'record': row_index, 'column': col, 'physical_line_end': reader.line_num,
                                  'value': value, 'cell_type': 'blank' if value == '' else 'string',
                                  'formula_status': 'TEXT_NOT_EXECUTED' if value.startswith(('=', '+', '-', '@')) else 'NOT_APPLICABLE'}
                        records.append(record)
                        entry['last_position'] = {'record': row_index, 'column': col}
                    if entry['status'] == 'TRUNCATED':
                        break
            entry['records_read'] = len(records)
            manifest.update(sources=[entry], encoding='utf-8-sig', type_inference='DISABLED')
        else:
            inventory, cached, formulas = read_excel(path, args.sheet, args.max_cells, records.append)
            try:
                by_sheet = {}
                for record in records:
                    if record['cell_type'] == 'f':
                        record['formula_status'] = 'MISSING_CACHE_UNKNOWN'
                        record['cached_value'] = None
                        by_sheet.setdefault(record['sheet'], {})[record['cell']] = record
                    elif record['cell_type'] == 'e':
                        record['error_status'] = 'EXCEL_ERROR'
                for name, wanted in by_sheet.items():
                    cw = cached[name]
                    cw.reset_dimensions()
                    end_row = max(r['row'] for r in wanted.values())
                    for row in cw.iter_rows(max_row=end_row):
                        for cell in row:
                            record = wanted.get(getattr(cell, 'coordinate', ''))
                            if record is not None:
                                record['cached_value'] = serial(cell.value)
                                record['cached_type'] = cell.data_type
                                record['formula_status'] = 'CACHE_ERROR' if cell.data_type == 'e' else 'MISSING_CACHE_UNKNOWN' if cell.value is None else 'CACHE_UNVERIFIED'
            finally:
                cached.close()
                formulas.close()
            manifest['sources'] = inventory
            manifest['limitations'].append('Explicit worksheet cells are emitted; implicit empty grid gaps are not records. Worksheet dimension declarations are advisory. Shapes, charts, comments and embedded objects are not extracted.')
        manifest['record_count'] = len(records)
        manifest['coverage'] = 'PARTIAL' if any(s['status'] != 'READ' for s in manifest['sources']) else 'COMPLETE_FOR_SUPPORTED_CELL_SCOPE'
        manifest['outputs'] = ['cells.json', 'manifest.json']
        out.mkdir(mode=0o700, parents=False, exist_ok=False)
        write_json(out / 'cells.json', records)
        write_json(out / 'manifest.json', manifest)
        print(json.dumps({'status': 'READ', 'coverage': manifest['coverage'], 'manifest': str(out / 'manifest.json'), 'record_count': len(records)}))
        return 0
    except ReadError as exc:
        print(json.dumps({'status': exc.code, 'message': exc.message}))
    except UnicodeDecodeError:
        print(json.dumps({'status': 'ENCODING_ERROR', 'message': 'CSV/TSV must be UTF-8 or UTF-8 BOM; request an explicit UTF-8 export.'}))
    except (OSError, ValueError, TypeError, KeyError, csv.Error, zipfile.BadZipFile, ET.ParseError) as exc:
        print(json.dumps({'status': 'READ_ERROR', 'error_type': type(exc).__name__, 'message': 'Unreadable, corrupt, protected or invalid source/output path. No input was modified. Inspect any partial output directory before retrying with a new directory.'}))
    return 2


if __name__ == '__main__':
    sys.exit(main())
