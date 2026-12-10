# Built-in local PDF reading

Prefer the host's existing native attachment parser and visual page access when available. A user with a supported visual model and readable attachments can proceed directly; running this script is not a mandatory first step. Use `scripts/read_pdf.py` from this skill's base directory only when local text extraction or page rendering is needed. No separate PDF Skill is required. Python 3.9+ and the separately installed `pypdf` package are required for PDF parsing and text extraction. The optional `PyMuPDF` package (import name `fitz`) enables full-page PNG rendering. No third-party packages are bundled, installed automatically, or fetched over the network.

```sh
python3 scripts/read_pdf.py --check
python3 scripts/read_pdf.py --input /authorized/source.pdf --output-dir /authorized/new-output
python3 scripts/read_pdf.py --input /authorized/source.pdf --output-dir /authorized/new-selected-output --pages 1,3-5
```

`--check` only reports dependency availability; it does not process a document. Dependencies belong to the execution environment, not the skill bundle. If a package is missing, prefer existing native attachment/visual capability or request readable exported page images/text. Installation is optional, not the default user workflow: only if needed and authorized, install the identified package in the chosen environment. Do not substitute another file. A package named `fitz` that is not PyMuPDF is not a valid renderer; rendering errors remain explicit in the manifest.

## Input and output contract

- `--input` must be an accessible local file. The source is opened read-only. There is no password argument, password logging, URL retrieval, external OCR, or external write.
- `--output-dir` must not exist, including as a symlink. Its parent must already exist. The script creates the directory with owner-only permissions and creates each output file exclusively. Existing directories and files are never overwritten. An unsuccessful attempt may leave a diagnostic directory: retain it for evidence and use a different new directory for a retry.
- `--pages` accepts 1-based comma-separated numbers and inclusive ranges, such as `1,3-5`. It deduplicates and sorts page numbers. Invalid, reversed, out-of-document, or greater-than-200-page selections are rejected. Without selection, documents above 200 pages process the first 200 and explicitly list the remaining page ranges as unprocessed.
- JSON is printed to stdout. After successful output-directory creation, a `manifest.json` is also written where possible, including on dependency, encryption, and parse failures. Failures before directory creation only return stdout JSON. Capture exit code and stderr as execution evidence; parser libraries may emit diagnostic warnings to stderr.
- Each selected page has a `page-NNNN.txt` when extraction succeeds, including an empty file when no text layer is found. When rendering is available and succeeds, it also has a full-page `page-NNNN.png`. Embedded images are not extracted or substituted for whole pages.
- Every page record reports text status, extracted/saved character counts, truncation, artifact paths, rendering status/dimensions, `ocr_performed: false`, and `visual_verification: NOT_PERFORMED`. Missing or failed artifacts have null paths and explicit statuses.
- The manifest distinguishes `total_pages`, `selected_pages`, `processed_pages` (attempted pages, not necessarily successful), and `unprocessed_page_ranges` as inclusive pairs. A null total or unprocessed range means the document could not be inspected, not zero pages.

## Bounds and incomplete results

Inputs above 20 MiB are rejected. At most 200 pages are processed per invocation. Saved text is capped at 100,000 characters per page and 1,000,000 characters in total; `text_truncated` and extracted/saved counts explicitly show loss. These limits constrain input size and saved outputs, not parser CPU or peak memory during decompression or text extraction. Use host resource isolation for untrusted files; this script is not a hostile-PDF sandbox.

PNG rendering uses a maximum scale of 2 and reduces scale to keep each side at or below 1,600 pixels and the image at or below 2,560,000 pixels. Dimensions are checked before writing. Oversized or invalid renders are reported as `RENDER_FAILED`, not saved as successful images. The rendering limit can make small text unreadable: never infer unreadable digits from totals. Request an authorized, readable page export when needed.

`PARTIAL` with exit 0 means outputs were generated but selected/remaining-page coverage, missing renderer, failed rendering/extraction, empty text layers, or truncation requires follow-up. `ARTIFACTS_READY` with exit 0 only means all pages were selected and produced nonempty, untruncated text plus full-page renders. It does **not** mean semantic, visual, or invoice review is complete. In every case, `verification_complete` is false for generated results. A mixed page can have extractable text while important invoice values exist only in its image regions. No text layer is proof of complete document coverage; this tool never performs OCR.

Exit 2 indicates an input, dependency, encrypted-document, parse, limit, or local I/O error. `ENCRYPTED` is returned for any encrypted PDF without attempting decryption, including files with empty passwords: request an authorized unencrypted copy. `DEPENDENCY_MISSING` identifies missing `pypdf`; missing PyMuPDF instead permits text-only `PARTIAL` results. Error messages deliberately omit passwords and raw exception details.

## Required review after reading

Read the manifest first. Account for every source page, including pages deliberately not selected and pages beyond the limit. Do not call selected-page extraction full-document coverage. If images exist, a visually capable model or authorized human must inspect complete page renders and compare critical identifiers, parties, dates, currency, tax, and total against extracted text. If no renderer is available, clearly disclose that full-page visual inspection was not performed; do not treat embedded images or extracted text as an equivalent. Request a supported visual capability or a readable export when the task requires it.

Retain UNKNOWN for missing, masked, or unreadable values and preserve conflicting sources. Do not infer a zero amount from a missing field. Continue with the invoice field, arithmetic, duplicate, and batch-coverage workflows only to the extent supported by the actual evidence. Report `authenticity: NOT_VERIFIED` and `EXTERNAL_WRITE=NOT_EXECUTED`. The script's local artifact creation is not an accounting-system write, payment, or official verification.
