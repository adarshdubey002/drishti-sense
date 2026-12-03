from pathlib import Path

import pytest

from dashboard import app as dashboard


def test_report_escapes_untrusted_html(tmp_path, monkeypatch):
    output = tmp_path / "sitreps"
    output.mkdir()
    (output / "sample.md").write_text("<script>alert(1)</script>", encoding="utf-8")
    monkeypatch.setattr(dashboard.settings, "output_dir", tmp_path)

    response = dashboard.app.test_client().get("/report/sample.md")

    assert response.status_code == 200
    assert b"&lt;script&gt;" in response.data
    assert b"<script>" not in response.data


@pytest.mark.parametrize("name", ["../secret.md", "..", "%2e%2e%2fsecret.md"])
def test_report_rejects_path_traversal(tmp_path, monkeypatch, name):
    output = tmp_path / "sitreps"
    output.mkdir()
    monkeypatch.setattr(dashboard.settings, "output_dir", tmp_path)

    response = dashboard.app.test_client().get(f"/report/{name}")

    assert response.status_code == 404


def test_report_rejects_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard.settings, "output_dir", tmp_path)

    response = dashboard.app.test_client().get("/report/missing.md")

    assert response.status_code == 404
