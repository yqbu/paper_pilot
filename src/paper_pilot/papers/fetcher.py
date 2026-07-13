from __future__ import annotations

from pathlib import Path

import httpx


def download_pdf(pdf_url: str, output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    response = httpx.get(pdf_url, timeout=60.0, follow_redirects=True)
    response.raise_for_status()
    content_type = response.headers.get("content-type", "")
    if "pdf" not in content_type.lower() and not response.content.startswith(b"%PDF"):
        raise ValueError(f"下载内容不是 PDF: {pdf_url}")
    path.write_bytes(response.content)
    return path
