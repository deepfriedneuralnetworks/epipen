import pytest

from epr import cli


@pytest.fixture(autouse=True)
def _restore_cli_kb_binding(monkeypatch):
    """cli.main() rebinds the module-level KB paths; keep tests order-independent."""
    monkeypatch.setattr(cli, "WORK_KB", cli.WORK_KB)
    monkeypatch.setattr(cli, "RUNS", cli.RUNS)
