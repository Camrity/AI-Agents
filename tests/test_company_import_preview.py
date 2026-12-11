import sys
from unittest.mock import patch

import pytest

from scripts import import_company_questions as importer


def test_preview_counts_company_windows_without_opening_transaction(
    tmp_path, capsys, monkeypatch
):
    company = tmp_path / "example"
    company.mkdir()
    content = "ID,URL,Title,Difficulty,Acceptance %,Frequency %\n1,https://leetcode.com/problems/two-sum,Two Sum,Easy,57%,90%\n"
    for name in ("all.csv", "thirty-days.csv"):
        (company / name).write_text(content)
    monkeypatch.setattr(
        sys, "argv", ["import_company_questions", str(tmp_path), "--dry-run"]
    )
    with patch.object(importer.SessionLocal, "begin") as begin:
        importer.main()
        assert (
            capsys.readouterr().out
            == "Questions: 1 | Companies: 1 | Company/window entries: 2\n"
        )
        (company / "all.csv").write_text(content.replace("90%", "105%"))
        with pytest.raises(ValueError, match="out of range"):
            importer.main()
        begin.assert_not_called()
