"""PrintBase quickstart: list printers, print a PDF by URL, print raw ZPL, wait.

Run with:
    PRINTBASE_API_KEY=pb_live_... python examples/quickstart.py
"""

from __future__ import annotations

import os

from printbase import PrintBase, APIError, PrintJobTimeoutError

client = PrintBase(os.environ["PRINTBASE_API_KEY"])
# For mainland China: PrintBase(os.environ["PRINTBASE_API_KEY"], server=SERVER_CN)

try:
    # 1. List printers
    printers = client.list_printers()
    for printer in printers:
        print(f"printer {printer.code}: {printer.name} ({printer.status})")
    if not printers:
        raise SystemExit("no printers connected — start the PrintBase desktop agent first")

    printer_code = printers[0].code

    # 2. Print a PDF by URL
    pdf_job = client.create_print_job(
        printer_code=printer_code,
        content_type="pdf",
        content_url="https://example.com/invoice.pdf",
        copies=1,
    )
    print("created PDF job:", pdf_job.id)

    # 3. Print raw ZPL from bytes (the SDK base64-encodes for you)
    zpl = b"^XA^FO50,50^ADN,36,20^FDHello, PrintBase!^FS^XZ"
    zpl_job = client.create_print_job(
        printer_code=printer_code,
        content_type="raw",
        content=zpl,
    )
    print("created ZPL job:", zpl_job.id)

    # 4. Wait for completion (a failed print is returned, not raised)
    final = client.wait_for_print_job(zpl_job.id, timeout=120.0, interval=2.0)
    print("final status:", final.status)
except APIError as e:
    print(f"API error {e.status_code} {e.code}: {e.message}")
except PrintJobTimeoutError:
    print("job did not finish within the timeout")
