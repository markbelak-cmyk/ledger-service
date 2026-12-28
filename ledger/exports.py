"""Invoice export storage helpers."""

from pathlib import Path


def read_invoice_export(export_dir: Path, filename: str) -> bytes:
    """Read a previously generated invoice export from disk."""
    target = export_dir / filename
    if not target.exists():
        raise FileNotFoundError(f"Export not found: {filename}")
    return target.read_bytes()
