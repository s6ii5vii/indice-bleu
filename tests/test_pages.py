import json
import re

import pytest
from test_scoring import _agg

from indice_bleu.league import compare, season_method
from indice_bleu.pages import page_data, write_page


def _league():
    agg = _agg(30).assign(match_passes=1000.0, starts=10, nation="ENG")
    agg.loc[20:, "primary_role"] = "AM"
    agg.loc[0, ["player", "nation"]] = ["Zoé </script><b>", "FRA"]
    agg.loc[1, "minutes"] = 100.0
    agg.loc[[5, 25], "player"] = ["Winger", "Playmaker"]
    agg["pressured_passes"] = float("nan")  # a count this provider never records
    return agg


def test_page_shows_the_same_numbers_as_the_compare_command():
    agg = _league()
    data = page_data(agg, season_method(), draws=5, title="Test")
    assert set(data["pools"]) == {"W", "AM", "AM|W"} and "1" not in map(str, data["players"])
    table = compare(agg, ["Winger", "Playmaker"], draws=5)["scores"]
    for i in (5, 25):
        value, score, *_ = data["pools"]["AM|W"]["rows"][i]
        assert value == pytest.approx(table.at[i, "value"], abs=1e-4) and score == round(table.at[i, "indice_bleu"])
    assert [p["name"] for p in data["players"].values() if p["french"]] == ["Zoé </script><b>"]
    with pytest.raises(ValueError, match="lower --min-minutes"):
        page_data(agg.assign(minutes=10.0), season_method())


def test_page_is_one_file_that_no_player_name_can_break(tmp_path):
    data = page_data(_league(), season_method(), draws=5, title="Test", source="Test", private=False)
    html = write_page(data, tmp_path / "pages" / "test.html").read_text(encoding="utf-8")
    embedded = re.search(r'id="data">(.*?)</script>', html, re.S)[1]
    assert json.loads(embedded)["players"]["0"]["name"] == "Zoé </script><b>"
    assert html.count("url(data:font/woff2;base64,d09GMg") == 2  # the fonts travel with the page
    assert "Indice Bleu: Test</title>" in html and not re.search(r"__[A-Z]+__", html)
    assert not re.search(r"(src|href)=[\"']?(https?:)?//", html)  # links to sources are fine, loading anything is not
