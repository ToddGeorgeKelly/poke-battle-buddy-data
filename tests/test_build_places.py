"""build_places.py: the hand-written region tables in places/ are checked, then published as places.json."""
import copy, json
import pytest
import build_places as bp

URL = "https://bulbapedia.bulbagarden.net/wiki/"

TINY = {
    "name": "Tiny", "grid": [4, 3], "games": ["red-blue"],
    "places": {
        "home": {"n": "Home Town", "k": "town", "at": [0, 0], "url": URL + "Home_Town"},
        "road-1": {"n": "Road 1", "k": "route", "at": [1, 0], "url": URL + "Road_1"},
        "port": {"n": "Port City", "k": "town", "at": [2, 0], "url": URL + "Port_City"},
        "ship": {"n": "Ship", "k": "building", "in": "port", "url": URL + "Ship"},
        "sea-1": {"n": "Sea 1", "k": "sea", "at": [2, 2], "url": URL + "Sea_1"},
        "cave": {"n": "Cave", "k": "cave", "at": [3, 2], "url": URL + "Cave"},
    },
    "links": [["home", "road-1", "road-1"], ["road-1", "port", "road-1"], ["port", "sea-1", "sea-1"],
              ["sea-1", "cave", None]],
    "alias": {"Road 1": "road-1", "Ship (B1F)": "ship", "Port City Trade": "port"},
    "skip": {"Far Island": "another region's map"},
}


@pytest.fixture
def tiny():
    return copy.deepcopy(TINY)


def errors(region):
    return bp.check("tiny", region)


def test_a_good_region_has_no_errors(tiny):
    assert errors(tiny) == []


def test_build_ships_regions_without_the_skip_list(tiny):
    doc = bp.build({"tiny": tiny}, built="2026-11-25T00:00:00Z")
    assert doc["schema"] == 1 and doc["built"] == "2026-11-25T00:00:00Z"
    assert set(doc["regions"]["tiny"]) == {"name", "grid", "games", "places", "links", "alias"}
    assert doc["regions"]["tiny"]["places"]["ship"] == TINY["places"]["ship"]


def test_build_fails_on_a_bad_region(tiny):
    tiny["links"].append(["home", "nowhere", None])
    with pytest.raises(SystemExit, match="nowhere"):
        bp.build({"tiny": tiny}, built="x")


def test_unknown_ids_in_links_alias_and_in_are_errors(tiny):
    tiny["links"].append(["home", "nowhere", None])
    tiny["alias"]["Lost"] = "gone"
    tiny["places"]["ship"]["in"] = "harbour"
    tiny["links"].append(["home", "port", "no-route"])
    text = " ".join(errors(tiny))
    assert "nowhere" in text and "gone" in text and "harbour" in text and "no-route" in text


def test_a_link_labelled_with_a_town_is_an_error(tiny):
    tiny["links"].append(["home", "cave", "port"])
    assert any("port" in e for e in errors(tiny))


def test_two_top_level_places_on_one_spot_is_an_error(tiny):
    tiny["places"]["cave"]["at"] = [2, 2]
    assert any("[2, 2]" in e for e in errors(tiny))


def test_a_spot_outside_the_grid_is_an_error(tiny):
    tiny["places"]["cave"]["at"] = [4, 2]
    assert any("cave" in e and "grid" in e for e in errors(tiny))


def test_a_top_level_place_needs_a_spot_and_a_building_inside_one_has_none(tiny):
    del tiny["places"]["cave"]["at"]
    tiny["places"]["ship"]["at"] = [3, 0]
    text = " ".join(errors(tiny))
    assert "cave" in text and "ship" in text


def test_duplicate_and_reversed_links_are_errors(tiny):
    tiny["links"].append(["port", "road-1", "road-1"])
    assert any("twice" in e for e in errors(tiny))


def test_a_link_to_itself_is_an_error(tiny):
    tiny["links"].append(["home", "home", None])
    assert any("itself" in e for e in errors(tiny))


def test_a_place_cut_off_from_the_first_town_is_an_error(tiny):
    tiny["links"].remove(["sea-1", "cave", None])
    assert any("cave" in e and "reach" in e for e in errors(tiny))


def test_a_ferry_joins_islands_for_the_reach_check_only(tiny):
    tiny["links"].remove(["sea-1", "cave", None])
    tiny["ferry"] = [["port", "cave"]]
    assert errors(tiny) == []
    assert "ferry" not in bp.build({"tiny": tiny}, built="x")["regions"]["tiny"]


def test_a_ferry_to_an_unknown_place_is_an_error(tiny):
    tiny["ferry"] = [["port", "atlantis"]]
    assert any("ferry" in e and "atlantis" in e for e in errors(tiny))


def test_an_unknown_kind_is_an_error(tiny):
    tiny["places"]["cave"]["k"] = "volcano"
    assert any("volcano" in e for e in errors(tiny))


def test_a_url_off_bulbapedia_is_an_error(tiny):
    tiny["places"]["cave"]["url"] = "https://example.com/wiki/Cave"
    assert any("cave" in e and "url" in e for e in errors(tiny))


def test_a_name_both_aliased_and_skipped_is_an_error(tiny):
    tiny["skip"]["Road 1"] = "oops"
    assert any("Road 1" in e for e in errors(tiny))


def test_skipped_matches_a_name_and_its_floors_only():
    skip = {"Lost Cave": "Sevii"}
    assert bp.skipped("Lost Cave", skip) and bp.skipped("Lost Cave (room 1)", skip)
    assert not bp.skipped("Lost Cave Entrance", skip) and not bp.skipped("Road 1", skip)


def test_write_keeps_the_file_when_only_built_changed(tmp_path, tiny):
    path = tmp_path / "places.json"
    assert bp.write(bp.build({"tiny": tiny}, built="a"), str(path))
    assert not bp.write(bp.build({"tiny": tiny}, built="b"), str(path))
    assert json.loads(path.read_text())["built"] == "a"
    tiny["places"]["home"]["n"] = "Home Village"
    assert bp.write(bp.build({"tiny": tiny}, built="c"), str(path))


# MARK: Per-game aliases (one map for several games where a name means a different place in one of them)

def test_a_game_alias_overrides_the_shared_alias_for_that_game_only(tiny):
    tiny["games"] = ["red-blue", "yellow"]
    tiny["game_alias"] = {"yellow": {"Port City Trade": "ship", "Road 1": None}}
    assert errors(tiny) == []
    assert bp.place_for(tiny, "yellow", "Port City Trade") == "ship"
    assert bp.place_for(tiny, "red-blue", "Port City Trade") == "port"
    assert bp.place_for(tiny, "yellow", "Road 1") is None
    assert bp.place_for(tiny, "red-blue", "Road 1") == "road-1"
    assert bp.place_for(tiny, "red-blue", "Far Island") is None


def test_build_ships_game_alias_only_when_a_region_has_one(tiny):
    assert "game_alias" not in bp.build({"tiny": tiny}, built="x")["regions"]["tiny"]
    tiny["game_alias"] = {"red-blue": {"Road 1": None}}
    assert bp.build({"tiny": tiny}, built="x")["regions"]["tiny"]["game_alias"] == {"red-blue": {"Road 1": None}}


def test_a_game_alias_for_another_game_or_an_unknown_place_is_an_error(tiny):
    tiny["game_alias"] = {"gold-silver": {"Road 1": None}, "red-blue": {"Port City Trade": "lighthouse"}}
    text = " ".join(errors(tiny))
    assert "gold-silver" in text and "lighthouse" in text


def test_a_game_alias_for_a_skipped_name_is_an_error(tiny):
    tiny["game_alias"] = {"red-blue": {"Far Island": "port"}}
    assert any("Far Island" in e for e in errors(tiny))


# MARK: Big towns (a city drawn as a larger tile, like Lumiose)

def test_a_big_town_is_fine_and_ships_inside_its_place(tiny):
    tiny["places"]["port"]["big"] = True
    assert errors(tiny) == []
    assert bp.build({"tiny": tiny}, built="x")["regions"]["tiny"]["places"]["port"]["big"] is True


def test_only_a_town_may_be_big(tiny):
    tiny["places"]["cave"]["big"] = True
    assert any("cave" in e and "big" in e for e in errors(tiny))


def test_big_must_be_true(tiny):
    for bad in (False, 1, "yes"):
        tiny["places"]["port"]["big"] = bad
        assert any("port" in e and "big" in e for e in errors(tiny)), bad


# MARK: Map labels (names drawn on the map that aren't places, like Alola's island names)

def test_labels_are_fine_and_ship_only_when_a_region_has_them(tiny):
    assert "labels" not in bp.build({"tiny": tiny}, built="x")["regions"]["tiny"]
    tiny["labels"] = [{"n": "Tiny Island", "at": [3, 0]}]
    assert errors(tiny) == []
    assert bp.build({"tiny": tiny}, built="x")["regions"]["tiny"]["labels"] == [{"n": "Tiny Island", "at": [3, 0]}]


def test_a_label_needs_a_name(tiny):
    tiny["labels"] = [{"n": "", "at": [3, 0]}, {"at": [1, 1]}]
    assert len([e for e in errors(tiny) if "label" in e and "name" in e]) == 2


def test_a_label_outside_the_grid_or_without_a_spot_is_an_error(tiny):
    tiny["labels"] = [{"n": "Far Off", "at": [4, 0]}, {"n": "Nowhere"}]
    text = " ".join(errors(tiny))
    assert "Far Off" in text and "grid" in text and "Nowhere" in text


def test_a_label_on_a_places_spot_is_an_error(tiny):
    tiny["labels"] = [{"n": "Over The Port", "at": [2, 0]}]
    assert any("Over The Port" in e and "port" in e for e in errors(tiny))


def test_two_labels_on_one_spot_is_an_error(tiny):
    tiny["labels"] = [{"n": "North", "at": [3, 0]}, {"n": "South", "at": [3, 0]}]
    assert any("North" in e and "South" in e for e in errors(tiny))
