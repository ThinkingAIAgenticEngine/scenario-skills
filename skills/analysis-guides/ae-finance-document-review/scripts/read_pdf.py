#!/usr/bin/env python3
"""Bounded local PDF text extraction and optional full-page rendering; never OCR."""
import argparse
import importlib
import json
import math
import os
from pathlib import Path
import re
import sys

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_PAGES = 200
MAX_TEXT_PER_PAGE = 100000
MAX_TEXT_TOTAL = 1000000
MAX_RENDER_SIDE = 1600
MAX_RENDER_PIXELS = 2560000


def dependencies():
    modules, info = {}, {}
    for name, package in [('pypdf', 'pypdf'), ('fitz', 'PyMuPDF')]:
        try:
            modules[name] = importlib.import_module(name)
            info[name] = {'package': package, 'available': True}
        except Exception:
            info[name] = {'package': package, 'available': False}
    return modules, info


def select_pages(spec, count):
    if spec is None:
        return list(range(1, min(count, MAX_PAGES) + 1)), count > MAX_PAGES
    selected = set()
    for part in spec.split(','):
        match = re.fullmatch(r'([1-9][0-9]*)(?:-([1-9][0-9]*))?', part.strip())
        if not match:
            raise ValueError('Invalid page selection')
        first = int(match.group(1)); last = int(match.group(2) or first)
        if first > last or first > count or last > count:
            raise ValueError('Page selection outside document')
        if last - first + 1 > MAX_PAGES:
            raise ValueError('Selection exceeds page limit')
        selected.update(range(first, last + 1))
        if len(selected) > MAX_PAGES:
            raise ValueError('Selection exceeds page limit')
    return sorted(selected), False


def complement_ranges(selected, count):
    result, previous = [], 0
    for page in selected + [count + 1]:
        if page > previous + 1:
            result.append([previous + 1, page - 1])
        previous = page
    return result


def run(args):
    modules, dep = dependencies()
    base = {'schema_version': 1, 'dependencies': dep, 'ocr_performed': False,
            'authenticity': 'NOT_VERIFIED', 'external_write': 'NOT_EXECUTED',
            'limits': {'file_bytes': MAX_FILE_BYTES, 'processed_pages': MAX_PAGES,
                       'text_characters_per_page': MAX_TEXT_PER_PAGE,
                       'text_characters_total': MAX_TEXT_TOTAL,
                       'render_max_side': MAX_RENDER_SIDE, 'render_max_pixels': MAX_RENDER_PIXELS},
            'limitations': ['Text extraction is not OCR or proof of visual coverage.',
                            'Rendered pages require visual inspection by a capable reader.',
                            'Embedded images are never substituted for full-page renders.',
                            'Limits bound input size and saved output, not parser CPU or peak memory.'],
            'installation_advice': 'If permitted, ask the user to authorize installation of missing packages pypdf and/or PyMuPDF into the chosen Python environment. This tool never installs packages.'}
    if args.check:
        base.update(status='DEPENDENCY_CHECK', required_missing=[] if 'pypdf' in modules else ['pypdf'], optional_missing=[] if 'fitz' in modules else ['PyMuPDF'])
        return base, 0
    base.update(total_pages=None, selected_pages=[], processed_pages=[], unprocessed_page_ranges=None,
                pages=[], incomplete=True, visual_verification='NOT_PERFORMED', text_truncated=False)
    if not args.input or not args.output_dir:
        return dict(base, status='INPUT_ERROR', reason='--input and --output-dir are required'), 2
    inp, output = Path(args.input), Path(args.output_dir)
    if not inp.is_file():
        return dict(base, status='INPUT_ERROR', reason='Input is not an accessible local regular file'), 2
    try:
        size = inp.stat().st_size
        if size > MAX_FILE_BYTES:
            return dict(base, status='LIMIT_EXCEEDED', reason='Input exceeds file size limit', input_bytes=size), 2
        if output.exists() or output.is_symlink():
            return dict(base, status='OUTPUT_EXISTS', reason='Output directory must not already exist'), 2
        output.mkdir(mode=0o700, parents=False, exist_ok=False)
    except OSError:
        return dict(base, status='IO_ERROR', reason='Cannot inspect input or create new output directory'), 2

    def finish(status, code, **extra):
        base.update(status=status, **extra)
        if code and base.get('total_pages') is not None:
            base['unprocessed_page_ranges'] = complement_ranges(base['processed_pages'], base['total_pages'])
        try:
            with (output / 'manifest.json').open('x', encoding='utf-8') as stream:
                json.dump(base, stream, ensure_ascii=False, indent=2)
        except OSError:
            return dict(base, status='OUTPUT_ERROR', reason='Could not write manifest'), 2
        return base, code

    if 'pypdf' not in modules:
        return finish('DEPENDENCY_MISSING', 2, required_missing=['pypdf'])
    renderer = None
    try:
        # Keep the source stream read-only and open for lazy page reads.
        with inp.open('rb') as stream:
            try:
                reader = modules['pypdf'].PdfReader(stream, strict=False)
                if reader.is_encrypted:
                    return finish('ENCRYPTED', 2, reason='Password-protected PDFs are not opened; provide an authorized unencrypted copy. No password is accepted or logged.')
                count = len(reader.pages)
            except Exception:
                return finish('UNREADABLE', 2, reason='PDF could not be parsed; provide an accessible copy')
            base['total_pages'] = count
            if count == 0:
                return finish('UNREADABLE', 2, reason='PDF has no pages', unprocessed_page_ranges=[])
            try:
                selected, capped = select_pages(args.pages, count)
            except (ValueError, OverflowError):
                return finish('INPUT_ERROR', 2, reason='Invalid, out-of-range, or oversized --pages selection', unprocessed_page_ranges=[[1, count]])
            base.update(selected_pages=selected, unprocessed_page_ranges=complement_ranges(selected, count),
                        page_limit_applied=capped, selection_scope='explicit' if args.pages else 'all_requested')
            if 'fitz' in modules:
                try:
                    renderer = modules['fitz'].open(str(inp))
                except Exception:
                    renderer = None
            base['rendering_available'] = renderer is not None
            used = 0
            for number in selected:
                item = {'page': number, 'text_status': 'NOT_ASSESSED', 'text_file': None,
                        'text_truncated': False, 'image_file': None, 'render_status': 'UNAVAILABLE',
                        'visual_verification': 'NOT_PERFORMED', 'ocr_performed': False}
                try:
                    raw = reader.pages[number - 1].extract_text() or ''
                    allowance = max(0, min(MAX_TEXT_PER_PAGE, MAX_TEXT_TOTAL - used))
                    saved = raw[:allowance]; used += len(saved)
                    item.update(text_status='EXTRACTED' if raw.strip() else 'EMPTY_TEXT_LAYER',
                                extracted_characters=len(raw), saved_characters=len(saved), text_truncated=len(saved) < len(raw))
                    name = 'page-%04d.txt' % number
                    with (output / name).open('x', encoding='utf-8') as dest:
                        dest.write(saved)
                    item['text_file'] = name
                except Exception:
                    item['text_status'] = 'EXTRACTION_FAILED'
                if renderer is not None:
                    try:
                        page = renderer.load_page(number - 1)
                        width, height = page.rect.width, page.rect.height
                        if not all(math.isfinite(v) and v > 0 for v in (width, height)):
                            raise ValueError('Invalid page dimensions')
                        # One-pixel margin accommodates raster bounding-box rounding.
                        scale = min(2.0, (MAX_RENDER_SIDE - 1) / width, (MAX_RENDER_SIDE - 1) / height,
                                    math.sqrt((MAX_RENDER_PIXELS - 2 * MAX_RENDER_SIDE) / (width * height)))
                        pix = page.get_pixmap(matrix=modules['fitz'].Matrix(scale, scale), alpha=False)
                        if pix.width > MAX_RENDER_SIDE or pix.height > MAX_RENDER_SIDE or pix.width * pix.height > MAX_RENDER_PIXELS:
                            raise ValueError('Rendered output exceeds limits')
                        name = 'page-%04d.png' % number
                        with (output / name).open('xb') as dest:
                            dest.write(pix.tobytes('png'))
                        item.update(render_status='RENDERED_FULL_PAGE', image_file=name,
                                    image_width=pix.width, image_height=pix.height)
                    except Exception:
                        item['render_status'] = 'RENDER_FAILED'
                base['pages'].append(item); base['processed_pages'].append(number)
            base['text_truncated'] = any(p['text_truncated'] for p in base['pages'])
            base['incomplete'] = bool(base['unprocessed_page_ranges'] or base['text_truncated'] or any(
                p['text_status'] != 'EXTRACTED' or p['render_status'] != 'RENDERED_FULL_PAGE' for p in base['pages']))
            return finish('PARTIAL' if base['incomplete'] else 'ARTIFACTS_READY', 0,
                          verification_complete=False, saved_text_characters=used,
                          note='ARTIFACTS_READY only describes output generation; it never certifies document content coverage or review completion.')
    except OSError:
        return finish('IO_ERROR', 2, reason='Local file operation failed')
    except Exception:
        return finish('READ_ERROR', 2, reason='PDF processing failed', incomplete=True)
    finally:
        if renderer is not None:
            renderer.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--input')
    parser.add_argument('--output-dir')
    parser.add_argument('--pages', help='1-based comma-separated pages/ranges, e.g. 1,3-5')
    args = parser.parse_args()
    result, code = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__':
    sys.exit(main())
