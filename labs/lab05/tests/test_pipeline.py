import json
from pathlib import Path

import pandas as pd
import pytest

from labs.lab05 import analysis
from labs.lab05 import main as cli
from labs.lab05.parsing import RAW_COLUMNS, parse_page

DATA = Path(__file__).resolve().parents[1] / "data" / "variant_09"


def raw_row(record_id="A", y="10", x="1", group="group-1", date="2026-10-19", idx=1):
    return {
        "source_file": "page_1.html",
        "card_index": idx,
        "record_id": record_id,
        "observed_at": date,
        "group": group,
        "x": x,
        "y": y,
    }


def test_parse_page_skips_outside_container():
    html = """
    <aside><span class="y">999999</span></aside>
    <main id="measurements">
      <article class="measurement" data-id=" V-1 ">
        <time datetime="2026-10-19">Date</time>
        <span class="group"> group-1 </span>
        <span class="x"> 0 </span><span class="y"> 26,25 </span>
      </article>
      <article class="measurement"><span class="x">5</span></article>
    </main>"""
    records = parse_page(html, "page_1.html")
    assert len(records) == 2
    assert records[0] == {
        "source_file": "page_1.html",
        "card_index": 1,
        "record_id": "V-1",
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": "0",
        "y": "26,25",
    }
    assert records[1]["record_id"] == "" and records[1]["y"] == ""


@pytest.mark.parametrize("html", ["<p>x</p>", '<main id="measurements"></main>'])
def test_parse_page_structure_error(html):
    with pytest.raises(ValueError):
        parse_page(html, "p.html")


def clean_of(rows):
    return analysis.clean_records(pd.DataFrame(rows, columns=RAW_COLUMNS))


def test_cleaning_decimal_comma_missing_and_error():
    rows = [
        raw_row("A", y="26,25"),
        raw_row("B", y="—", idx=2),
        raw_row("C", y="", idx=3),
        raw_row("D", y="помилка", idx=4),
        raw_row("E", x="-1", idx=5),
        raw_row("F", date="2026-02-30", idx=6),
        raw_row("", idx=7),
        raw_row("G", y="0", idx=8),
    ]
    clean, rejected, dups = clean_of(rows)
    assert list(clean["record_id"]) == ["A", "B", "C", "G"]
    assert clean.loc[0, "y"] == pytest.approx(26.25)
    assert clean["y"].isna().tolist() == [False, True, True, False]
    assert clean.loc[3, "y"] == 0.0
    assert len(rejected) == 4 and dups == 0
    assert rejected["reason"].str.len().min() > 0


def test_duplicates_keep_first_valid():
    rows = [
        raw_row("A", x="abc", idx=1),  # непридатний - не рахується дублікатом
        raw_row("A", y="1", idx=2),
        raw_row("A", y="2", idx=3),
    ]
    clean, rejected, dups = clean_of(rows)
    assert len(clean) == 1 and clean.loc[0, "y"] == 1.0
    assert clean.loc[0, "card_index"] == 2
    assert len(rejected) == 1 and dups == 1


def control_clean():
    rows = [
        raw_row("A", x="1", y="10", idx=1),
        raw_row("B", x="2", y="", idx=2),
        raw_row("C", x="3", y="30", idx=3),
    ]
    return clean_of(rows)[0]


def test_control_example():
    clean = control_clean()
    summary = analysis.group_summary(clean, 30)
    row = summary.iloc[0]
    assert (row["rows"], row["known_y"], row["missing_y"]) == (3, 2, 1)
    assert row["mean_y"] == pytest.approx(20.0)
    assert row["median_y"] == pytest.approx(20.0)
    assert row["above_count"] == 1
    assert analysis.numpy_summary(clean)["std_y"] == pytest.approx(10.0)
    assert analysis.correlation_report(clean)["overall"] == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }


def test_correlation_minus_one():
    frame = pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [3.0, 2.0, 1.0]})
    result = analysis.pearson_result(frame)
    assert result["status"] == "ok" and result["pairs"] == 3
    assert result["r"] == pytest.approx(-1.0)


def test_correlation_constant_input():
    frame = pd.DataFrame({"x": [5.0, 5.0, 5.0], "y": [1.0, 2.0, 3.0]})
    assert analysis.pearson_result(frame) == {
        "pairs": 3,
        "r": None,
        "status": "constant_input",
    }


def test_quality_balance_error():
    with pytest.raises(analysis.ComputationError):
        analysis.build_quality(6, 1, 1, control_clean())


def test_full_run_on_variant_data(tmp_path, capsys):
    out = tmp_path / "run_01"
    assert cli.main(["--input-dir", str(DATA), "--output-dir", str(out)]) == 0
    assert "Готово" in capsys.readouterr().out
    assert sorted(p.name for p in out.iterdir()) == [
        "clean.csv",
        "group_summary.csv",
        "rejected.csv",
        "summary.json",
    ]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["variant"] == 9 and summary["threshold"] == 15
    assert summary["quality"] == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    assert summary["correlation"]["overall"]["pairs"] == 32
    assert summary["correlation"]["by_group"]["group-4"]["status"] == "constant_input"
    groups = pd.read_csv(out / "group_summary.csv")
    assert groups["rows"].tolist() == [9, 9, 8, 8]
    assert groups["known_y"].tolist() == [8, 8, 8, 8]
    rejected = pd.read_csv(out / "rejected.csv")
    assert len(rejected) == 4 and rejected["reason"].notna().all()


def test_nonempty_output_dir_not_overwritten(tmp_path, capsys):
    (tmp_path / "old.txt").write_text("x", encoding="utf-8")
    assert cli.main(["--input-dir", str(DATA), "--output-dir", str(tmp_path)]) == 1
    assert (tmp_path / "old.txt").read_text(encoding="utf-8") == "x"
    assert not (tmp_path / "summary.json").exists()


def test_missing_input_file(tmp_path, capsys):
    code = cli.main(["--input-dir", str(tmp_path), "--output-dir", str(tmp_path / "o")])
    assert code == 1
    assert "не знайдено" in capsys.readouterr().err
    assert not (tmp_path / "o").exists()


def test_all_rows_rejected(tmp_path, capsys):
    page = '<main id="measurements"><article class="measurement"></article></main>'
    for name in ("page_1.html", "page_2.html"):
        (tmp_path / name).write_text(page, encoding="utf-8")
    assert (
        cli.main(["--input-dir", str(tmp_path), "--output-dir", str(tmp_path / "o")])
        == 1
    )
    assert "придатних" in capsys.readouterr().err
