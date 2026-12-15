# PrintBase Python SDK

The official Python SDK for [PrintBase](https://printbase.cloud) — send print jobs to any local printer (including Zebra/ZPL label printers) through a simple cloud REST API.

## Install

```bash
pip install printbase
```

Requires Python 3.9+. Zero runtime dependencies.

## Safe retries

Set `idempotency_key` when creating a job. Assign one key per intended print (1–128 printable ASCII characters without spaces). After a timeout, retry with the same key and payload. A changed payload may return HTTP 409. Use a fresh key for an intentional reprint.

[Run the examples](https://github.com/PrintBase-Cloud/printbase-examples) · [Print job API](https://www.printbase.cloud/docs/api/print-jobs-api)

## Quickstart

```python
from printbase import PrintBase

client = PrintBase("pb_live_your_api_key")

# List printers
for printer in client.list_printers():
    print(printer.code, printer.name, printer.status)

# Print a PDF by URL
job = client.create_print_job(
    printer_code=42,
    content_type="pdf",
    content_url="https://example.com/invoice.pdf",
    copies=1,
)

# Print raw ZPL from bytes (the SDK base64-encodes for you)
zpl = b"^XA^FO50,50^ADN,36,20^FDHello, PrintBase!^FS^XZ"
job = client.create_print_job(
    printer_code=42,
    content_type="raw",
    content=zpl,
)

# Wait for completion
job = client.wait_for_print_job(job.id, timeout=120.0, interval=2.0)
print(job.status)  # "completed" or "failed"
```

## Region servers

The client defaults to the global endpoint. For mainland China, use the CN endpoint:

```python
from printbase import PrintBase, SERVER_CN, SERVER_GLOBAL

client = PrintBase("pb_live_your_api_key", server=SERVER_CN)
# SERVER_GLOBAL = "https://api.printbase.cloud" (default)
# SERVER_CN     = "https://cn.api.printbase.cloud"
```

## Error handling

All SDK errors inherit from `printbase.PrintBaseError`:

- `ValidationError` — invalid local arguments (e.g. both `printer_code` and `printer_id`, or no content source); raised before any HTTP request.
- `APIError` — the API returned a non-2xx response; carries `status_code`, `code`, and `message`.
- `PrintJobTimeoutError` — `wait_for_print_job` exceeded its deadline.

```python
from printbase import PrintBase, APIError, ValidationError, PrintJobTimeoutError

client = PrintBase("pb_live_your_api_key")
try:
    job = client.create_print_job(
        printer_code=42, content_type="pdf",
        content_url="https://example.com/invoice.pdf",
    )
    job = client.wait_for_print_job(job.id)
except ValidationError as e:
    print("bad arguments:", e)
except APIError as e:
    print(f"API error {e.status_code} {e.code}: {e.message}")
except PrintJobTimeoutError:
    print("job did not finish in time")
```

Note that a *failed print job* is a result, not an exception: `wait_for_print_job` returns the job with `status == "failed"`.

Network/transport failures (DNS, connection refused, socket timeout) propagate as Python's native exceptions from `urllib` (`urllib.error.URLError`, `socket.timeout`/`TimeoutError`) and are not wrapped.

Every model keeps the raw API response accessible via `.raw`, so fields added by the API before the SDK catches up are never lost.

## 中文快速开始

```bash
pip install printbase
```

```python
from printbase import PrintBase, SERVER_CN

# 中国大陆用户请使用 CN 服务器
client = PrintBase("pb_live_your_api_key", server=SERVER_CN)

# 列出打印机
for printer in client.list_printers():
    print(printer.code, printer.name, printer.status)

# 通过 URL 打印 PDF
job = client.create_print_job(
    printer_code=42,
    content_type="pdf",
    content_url="https://example.com/invoice.pdf",
    copies=1,
)

# 打印原始 ZPL 字节内容（SDK 会自动进行 base64 编码）
zpl = "^XA^FO50,50^ADN,36,20^FD你好，PrintBase!^FS^XZ".encode("utf-8")
job = client.create_print_job(
    printer_code=42,
    content_type="raw",
    content=zpl,
)

# 等待打印完成
job = client.wait_for_print_job(job.id, timeout=120.0, interval=2.0)
print(job.status)  # "completed" 或 "failed"
```

## License

MIT
