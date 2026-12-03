#!/usr/bin/env python3
"""Audit physical event properties and optionally report user-property availability.

Run ae-cli reads sequentially. Write the 12-column governance CSV and a
summary recording incomplete checks and the observed event date range.
"""
import argparse
import csv
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# System/internal columns, excluded from the per-column physical-property check
EXCLUDE_COLS = {'$part_event', '$part_date', '#kafka_offset', '#uuid',
                '#dw_create_time', '#dw_update_time', '#server_time', '#te_event_id'}

# Column-count cap for the window full-column scan; beyond it the scan is
# skipped (degraded) and candidates are selected by real_status only
MAX_WINDOW_SCAN_COLS = 300

# Columns per chunk in chunked scanning (sequential, no parallelism)
CHUNK_SIZE = 200

# Look back up to 730 elapsed days, bounded by observed partitions
MAX_TRACEBACK_DAYS = 730

# select_type -> property type (Chinese)
SELECT_TYPE_ZH = {
    'number': '数值',
    'string': '文本',
    'bool': '布尔',
    'datetime': '日期时间',
    'array_string': '列表',
    'row': '对象',
    'array_row': '对象组',
}

# real_status -> realtime availability status (Chinese)
REAL_STATUS_ZH = {
    'REAL_AVAILABLE': '可用',
    'UN_REAL_AVAILABLE': '不可用',
    'REAL_IN_USE': '使用中',
}

# has_connected -> connection status (Chinese)
CONNECTED_ZH = {
    True: '已连接',
    False: '未连接',
}

# data_status -> data status (Chinese)
DATA_STATUS_ZH = {
    'normal': '正常',
    'abnormal': '异常',
    'disconnected': '未接通',
}

CSV_HEADER = ['属性名', '属性中文名', '属性类型', '实时可用状态', '连接状态', '数据状态',
              '所属表', '上报事件列表', '最后上报时间', '距今天数', '分类', '处置建议']

# Global host (set by --host); when empty, the ae-cli default active host is used
HOST = None

SUGGEST = {
    '未绑定事件': '核对事件绑定及下游依赖',
    '未发现物理列': '核对物理列映射及埋点落地情况',
    '半年内未上报': '核对业务是否下线',
    '1年内未上报': '核对业务是否下线',
    '2年内未上报': '核对业务是否下线',
    '可查范围内无上报': '核对可查范围和上报情况',
    '实时不可用': '核对用户属性接入和实时可用状态',
}


def cli(args, retries=3):
    """Run one AE CLI read, retrying transient fetch failures."""
    cmd = ['ae-cli']
    if HOST:
        cmd += ['--host', HOST]
    cmd += args
    for attempt in range(retries):
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError('ae-cli command timed out') from error
        except OSError as error:
            raise RuntimeError('could not start ae-cli') from error
        for stream in (result.stdout, result.stderr):
            start = stream.find('{')
            if start < 0:
                continue
            try:
                response = json.loads(stream[start:])
            except json.JSONDecodeError:
                continue
            if isinstance(response, dict) and type(response.get('ok')) is bool:
                break
        else:
            raise RuntimeError('ae-cli returned no valid JSON response')
        if response['ok'] and result.returncode != 0:
            raise RuntimeError('ae-cli returned a nonzero exit code')
        error = response.get('error')
        if (not response['ok'] and isinstance(error, dict)
                and 'fetch failed' in str(error.get('message', '')) and attempt < retries - 1):
            time.sleep(2 * (attempt + 1))
            continue
        return response


def cli_data(args):
    response = cli(args)
    if not response['ok']:
        error = response.get('error')
        code = error.get('code') if isinstance(error, dict) else None
        raise RuntimeError(f"{' '.join(args[:3])} failed ({code or 'unknown error'})")
    if not isinstance(response.get('data'), dict):
        raise RuntimeError(f"{' '.join(args[:3])} returned no data object")
    return response['data']


def get_event_table(project_id, selected_ref=None):
    """Resolve a unique event view or verify an explicitly selected reference."""
    refs = set()
    offset = 0
    while True:
        data = cli_data([
            'analysis', 'sql-table', 'list', '--project-id', str(project_id),
            '--usage', 'analysis', '--limit', '200', '--offset', str(offset),
        ])
        items = data.get('items')
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise RuntimeError('sql-table list returned an invalid table list')
        for item in items:
            if item.get('table_type') != 'eventView':
                continue
            ref = item.get('sql_reference')
            if not isinstance(ref, str) or not re.fullmatch(r'"(?:[^"]|"")+"(?:\."(?:[^"]|"")+"){0,2}', ref):
                raise RuntimeError('eventView is missing a valid quoted sql_reference')
            refs.add(ref)
        if data.get('has_more') is False:
            break
        next_offset = data.get('next_offset')
        if data.get('has_more') is not True or type(next_offset) is not int or next_offset <= offset:
            raise RuntimeError('invalid sql-table pagination')
        offset = next_offset
    if selected_ref:
        if selected_ref not in refs:
            raise RuntimeError('--event-table does not match an authorized eventView sql_reference')
        return selected_ref
    if len(refs) != 1:
        message = 'Multiple event views found, choose --event-table from: ' + ', '.join(sorted(refs))
        raise RuntimeError(message if refs else 'No authorized eventView found')
    return refs.pop()


def get_columns(project_id, table_ref):
    data = cli_data([
        'analysis', 'sql-table', 'columns', '--project-id', str(project_id),
        '--table-ref', table_ref, '--usage', 'analysis',
    ])
    columns = data.get('columns')
    if not isinstance(columns, list) or any(
        not isinstance(col, dict) or not isinstance(col.get('column'), str) or not col['column']
        for col in columns
    ):
        raise RuntimeError('sql-table columns did not return usable column names')
    names = {col['column'] for col in columns}
    if '$part_date' not in names:
        raise RuntimeError('The selected event table has no $part_date partition column')
    return names


def run_sql(project_id, sql, width):
    """Read the single row returned by an aggregate query."""
    data = cli_data([
        'analysis', 'adhoc', 'run', '--project-id', str(project_id),
        '--model-type', 'sql', '--definition', json.dumps({'sql': sql}),
        '--preview-rows', '20',
    ])
    rows = data.get('rows')
    if (not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], list)
            or len(rows[0]) != width or data.get('has_more')):
        raise RuntimeError('SQL aggregate did not return the expected complete row')
    return rows[0]


def fetch_props(project_id, table_type, tmp_dir):
    """Read the private output file only after a complete metadata export."""
    with tempfile.TemporaryDirectory(prefix='properties-', dir=tmp_dir) as directory:
        output = Path(directory) / 'properties.json'
        data = cli_data([
            'analysis-meta', 'property', 'export', '--project-id', str(project_id),
            '--scope', table_type, '--output', str(output),
        ])
        if data.get('complete') is not True or type(data.get('row_count')) is not int:
            raise RuntimeError(f'{table_type} property export is incomplete')
        try:
            rows = json.loads(output.read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise RuntimeError(f'{table_type} property export file is unreadable') from error
        if not isinstance(rows, list) or len(rows) != data['row_count']:
            raise RuntimeError(f'{table_type} property export row count does not match the file')
        return rows


def physical_props(rows, table_type, issues):
    expected_type = table_type + '_prop'
    properties = {}
    repeated_names = set()
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            issues.append(f'{table_type} metadata row {index} is invalid')
            continue
        name = row.get('prop_name')
        if isinstance(name, str) and name in EXCLUDE_COLS:
            continue
        kind = row.get('prop_type')
        if kind in ('virtual_prop', 'dict_prop', 'exchange_rate_prop'):
            continue
        if (kind != expected_type or not isinstance(name, str) or not name.strip()
                or not isinstance(row.get('select_type'), str) or not row['select_type'].strip()):
            issues.append(f'{table_type} metadata row {index} lacks a verified physical name or type')
            continue
        if name in properties:
            repeated_names.add(name)
        properties[name] = row
    for name in sorted(repeated_names):
        issues.append(f'{table_type} property {name}: ambiguous duplicate metadata')
        del properties[name]
    return properties


def related_report_events(project_id, prop_name):
    data = cli_data([
        'analysis-meta', 'property', 'related-events', '--project-id', str(project_id),
        '--prop-name', prop_name,
    ])
    events = data.get('events')
    if not isinstance(events, list) or data.get('has_more') is True:
        raise RuntimeError('related-events did not return a complete binding list')
    report_events = []
    for event in events:
        if not isinstance(event, dict) or event.get('source_type') not in ('report', 'virtual_event'):
            raise RuntimeError('related-events has an unverified event source type')
        if event['source_type'] == 'report':
            name = event.get('event_name')
            if not isinstance(name, str) or not name:
                raise RuntimeError('a report event is missing its name')
            report_events.append((name, event.get('event_desc') or ''))
    return report_events


def quote_column(column):
    return '"' + column.replace('"', '""') + '"'


def audit_dates(project_id, table_ref):
    raw_day, raw_min, raw_max = run_sql(project_id, f"""
        SELECT CAST(CURRENT_DATE AS VARCHAR), MIN("$part_date"), MAX("$part_date")
        FROM {table_ref}
        WHERE "$part_date" BETWEEN CAST(date_add('day', -{MAX_TRACEBACK_DAYS}, CURRENT_DATE) AS VARCHAR)
          AND CAST(CURRENT_DATE AS VARCHAR)
    """, 3)
    try:
        today = datetime.date.fromisoformat(raw_day)
        if raw_min is None and raw_max is None:
            return today, None, None
        first, last = (datetime.date.fromisoformat(value) for value in (raw_min, raw_max))
    except (TypeError, ValueError) as error:
        raise RuntimeError('SQL returned an invalid event partition date range') from error
    if not today - datetime.timedelta(days=MAX_TRACEBACK_DAYS) <= first <= last <= today:
        raise RuntimeError('SQL returned event partitions outside the audit date range')
    return today, first, last


def classify(project_id, prop_name, physical_cols, table_ref, today, first, last, events):
    if not events:
        return '未绑定事件', '—', '—', '无'
    events_str = ';\n'.join(f'{name},{desc or "—"}' for name, desc in events)
    if prop_name not in physical_cols:
        return '未发现物理列', '—', '—', events_str
    if first is None:
        raise RuntimeError('no observed event partitions to trace reporting')
    # An event binding may use a super-event alias. Physical recency is
    # measured on the column across the selected event table.
    raw_last, = run_sql(project_id, f"""
        SELECT MAX("$part_date")
        FROM {table_ref}
        WHERE "$part_date" BETWEEN '{first}' AND '{last}'
          AND {quote_column(prop_name)} IS NOT NULL
    """, 1)
    if raw_last is None:
        return '可查范围内无上报', '—', '—', events_str
    try:
        last_report = datetime.date.fromisoformat(raw_last)
    except (TypeError, ValueError) as error:
        raise RuntimeError('SQL returned an invalid last report date') from error
    if not first <= last_report <= last:
        raise RuntimeError('SQL returned a last report date outside the observed range')
    days = (today - last_report).days
    if days <= 30:
        return None
    if days <= 180:
        category = '半年内未上报'
    elif days <= 365:
        category = '1年内未上报'
    else:
        category = '2年内未上报'
    return category, last_report.isoformat(), days, events_str


def csv_row(prop, table_label, category, last_report, days, events):
    select_type = prop['select_type']
    real_status = prop.get('real_status')
    data_status = prop.get('data_status')
    connected = prop.get('has_connected')
    real_status = real_status if isinstance(real_status, str) else '—'
    data_status = data_status if isinstance(data_status, str) else '—'
    return [
        prop['prop_name'],
        prop.get('prop_desc') or '—',
        SELECT_TYPE_ZH.get(select_type, select_type),
        REAL_STATUS_ZH.get(real_status, real_status or '—'),
        CONNECTED_ZH[connected] if type(connected) is bool else '—',
        DATA_STATUS_ZH.get(data_status, data_status or '—'),
        table_label, events, last_report, days, category, SUGGEST[category],
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project-id', required=True, type=int)
    ap.add_argument('--host', help='verified AE host, defaults to the active ae-cli host')
    ap.add_argument('--event-table', help='exact authorized eventView sql_reference')
    ap.add_argument('--window-days', type=int, default=10, help='1–30 dates including today')
    ap.add_argument('--include-user-props', action='store_true',
                    help='also report user properties that are not realtime-available')
    ap.add_argument('--force-window-scan', action='store_true',
                    help='force a single-SQL window full-column scan even beyond the column threshold')
    ap.add_argument('--chunk-scan', action='store_true',
                    help='run the window scan in sequential chunks of 200 columns')
    ap.add_argument('--output', help='CSV output path')
    args = ap.parse_args()
    if args.project_id <= 0:
        ap.error('--project-id must be positive')
    if not 1 <= args.window_days <= 30:
        ap.error('--window-days must be between 1 and 30')

    global HOST
    HOST = args.host
    project_id = args.project_id
    workspace = Path(os.environ.get('WORKSPACE', '.'))
    tmp_dir = workspace / 'tmp'
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out_csv = Path(args.output) if args.output else workspace / 'output' / '物理属性治理清单.csv'

    # 1. Event table, physical columns and observed range.
    table_ref = get_event_table(project_id, args.event_table)
    physical_cols = get_columns(project_id, table_ref) - EXCLUDE_COLS
    today, data_min, data_max = audit_dates(project_id, table_ref)
    issues = []
    if data_min is None:
        issues.append('No observed event partitions in the traceback window')
    elif (today - data_min).days < MAX_TRACEBACK_DAYS:
        issues.append('Observed event partitions cover less than 730 elapsed days')

    # 2. Coarse screen in the selected window.
    window_start = today - datetime.timedelta(days=args.window_days - 1)
    null_cols = set()
    window_scan_skipped = None
    checked_columns = 0
    cols_list = sorted(physical_cols)
    if len(cols_list) > MAX_WINDOW_SCAN_COLS and not (args.chunk_scan or args.force_window_scan):
        window_scan_skipped = f'Window scan skipped for {len(cols_list)} columns'
        issues.append(window_scan_skipped)
    elif cols_list:
        step = CHUNK_SIZE if args.chunk_scan and not args.force_window_scan else len(cols_list)
        for start in range(0, len(cols_list), step):
            chunk = cols_list[start:start + step]
            exprs = ', '.join(f'COUNT({quote_column(col)})' for col in chunk)
            sql = (f'SELECT {exprs} FROM {table_ref} '
                   f'WHERE "$part_date" BETWEEN \'{window_start}\' AND \'{today}\'')
            try:
                counts = run_sql(project_id, sql, len(chunk))
                if any(type(count) is not int or count < 0 for count in counts):
                    raise RuntimeError('invalid non-null counts')
            except RuntimeError as error:
                window_scan_skipped = f'Window scan failed for columns {start + 1}–{start + len(chunk)}: {error}'
                issues.append(window_scan_skipped)
                break
            checked_columns += len(chunk)
            null_cols.update(col for col, count in zip(chunk, counts) if count == 0)

    # 3. Classify candidate event properties without guessing on failed checks.
    event_props = physical_props(fetch_props(project_id, 'event', tmp_dir), 'event', issues)
    candidates = [
        name for name, prop in event_props.items()
        if name in null_cols or name not in physical_cols or prop.get('real_status') == 'UN_REAL_AVAILABLE'
    ]
    rows_out = []
    related_events_failed = 0
    checked_candidates = 0
    for name in candidates:
        try:
            events = related_report_events(project_id, name)
        except RuntimeError as error:
            related_events_failed += 1
            issues.append(f'Event property {name} binding: {error}')
            continue
        try:
            result = classify(project_id, name, physical_cols, table_ref, today, data_min, data_max, events)
        except RuntimeError as error:
            issues.append(f'Event property {name} traceback: {error}')
            continue
        checked_candidates += 1
        if result:
            rows_out.append(csv_row(event_props[name], '事件', *result))

    # 4. Optional user metadata audit has no historical reporting evidence.
    if args.include_user_props:
        try:
            user_props = physical_props(fetch_props(project_id, 'user', tmp_dir), 'user', issues)
        except RuntimeError as error:
            issues.append(f'User property export: {error}')
        else:
            for name, prop in user_props.items():
                state = prop.get('real_status')
                if state == 'UN_REAL_AVAILABLE':
                    rows_out.append(csv_row(prop, '用户', '实时不可用', '—', '—', '—'))
                elif state not in ('REAL_AVAILABLE', 'REAL_IN_USE'):
                    issues.append(f'User property {name}: unverified realtime availability')

    # 5. A limited run cannot claim all properties are healthy.
    if candidates and checked_candidates == 0 and not rows_out:
        status = 'ERROR'
    elif issues:
        status = 'PARTIAL'
    else:
        status = 'SUCCESS' if rows_out else 'EMPTY'
    summary = {
        'status': status,
        'project_id': project_id,
        'event_table': table_ref,
        'as_of_date': today.isoformat(),
        'data_range': [day.isoformat() if day else None for day in (data_min, data_max)],
        'window_start': window_start.isoformat(),
        'window_checked_columns': checked_columns,
        'window_total_columns': len(physical_cols),
        'candidate_count': len(candidates),
        'checked_candidates': checked_candidates,
        'problem_count': len(rows_out),
        'related_events_failed': related_events_failed,
        'include_user_props': args.include_user_props,
        'window_scan_skipped': window_scan_skipped,
        'issues': issues,
        'output': str(out_csv),
    }
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    summary_path = Path(str(out_csv) + '.summary.json')
    with out_csv.open('w', newline='', encoding='utf-8-sig') as file:
        writer = csv.writer(file)
        writer.writerow(CSV_HEADER)
        writer.writerows(rows_out)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if status == 'EMPTY':
        print('Conclusion: no problem properties found in the completed audit scope.', file=sys.stderr)
    sys.exit(1 if status == 'ERROR' else 0)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError) as error:
        print(json.dumps({'status': 'ERROR', 'issues': [str(error)]}, ensure_ascii=False))
        sys.exit(1)
