# Field contract

| Field | Type and normalization | Source check |
|---|---|---|
| file_id, item_id | Stable local strings | Map each source to every relevant invoice |
| document_type | Invoice, credit note, attachment, or UNKNOWN | Printed heading and layout |
| issuer, recipient | Strings; keep original names | Do not infer from filename |
| invoice_code, invoice_number | Strings, optional by invoice type | Preserve leading zeros; missing code is not automatically invalid |
| issuer_tax_id, recipient_tax_id | Strings or UNKNOWN | Include only when needed; mask in summaries |
| issue_date | ISO date only when unambiguous | Preserve raw date; ambiguous date needs review |
| currency, unit | Explicit currency and scale | A currency symbol alone may be ambiguous |
| quantity, unit_price, line_amount | Decimal strings or UNKNOWN | Preserve row and unit; identify tax-inclusive basis |
| subtotal, tax, total | Decimal strings or UNKNOWN | Preserve printed signs and tax labels |
| adjustments | Signed decimal values and stated reason | Missing adjustment evidence is not an explicit zero |
| payment_terms, business_reference | Optional strings | Extract only supplied facts |
| category, cost_center | Policy inputs, not inferred facts | Cite source or mark UNKNOWN |
| raw_value, normalized_value | Both retained per field | Never silently replace OCR output |
| source | file_id, page, row/region | For pasted text, cite line instead of invented page |
| field_status | READ, VISUALLY_CONFIRMED, UNKNOWN, CONFLICT | Describe actual checks; no invented probability |

Map source headings to these canonical fields with original heading, source type, normalization, and unresolved ambiguity. For example, a services invoice may use hours/rate while a goods invoice uses quantity/unit price; the pricing basis still must be confirmed. A local gross-amount label must not be mapped to net subtotal without evidence.

Locale handling: thousands and decimal separators depend on the document. Preserve `1,234` as ambiguous until the convention is known. Convert explicit parentheses for credits to a signed value only when the document convention is clear. An absent invoice code can be normal for some formats; do not apply one country's format rules universally. Extract a date as printed without making a current tax-law determination.

Bank details, personal addresses, phones, and signature images are not required in the default output. If explicitly needed, keep them only in the authorized detailed artifact; use masks in summaries. Original documents remain unchanged.
