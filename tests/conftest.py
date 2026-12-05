import pytest


@pytest.fixture(autouse=True)
def isolated_persistence(tmp_path,monkeypatch):
    """Ordinary tests never inherit real cloud credentials or write user plans."""
    monkeypatch.delenv('DATABASE_URL',raising=False)
    monkeypatch.delenv('VERCEL',raising=False)
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'operations.sqlite3'))
