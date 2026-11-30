"""build_catch.py, part 2: the hand-written shiny rules, locks and statuses, checked and folded into catch.json."""
import pytest
import build_catch as bc
import fake_catch as fake
import fake_shiny


def build(shiny=None, games=fake.GAMES):
    return bc.build(bc.parse_pokeapi(fake.POKEAPI), bc.parse_tracker(fake.TRACKER), commits={}, built="",
                    games=games, shiny=fake_shiny.shiny() if shiny is None else shiny,
                    form_keys=fake_shiny.FORM_KEYS | fake_shiny.EXTRA_KEYS)


@pytest.fixture
def doc():
    return build()


def broken(edit):
    """The fake files with one edit made, built: the build should refuse them."""
    s = fake_shiny.shiny()
    edit(s)
    return lambda: build(s)


# Odds


def test_odds_from_rolls():
    assert round(bc.odds(8192, 5), 1) == 1638.8       # Gen 4 Masuda
    assert round(bc.odds(4096, 4), 1) == 1024.4       # Legends: Z-A with the Shiny Charm
    assert bc.odds(4096, 1) == pytest.approx(4096)


# The shipped section


def test_without_hand_written_files_shiny_is_empty():
    doc = bc.build(bc.parse_pokeapi(fake.POKEAPI), bc.parse_tracker(fake.TRACKER), commits={}, built="",
                   games=fake.GAMES)
    assert doc["shiny"] == {}


def test_every_game_has_rules_and_notes_and_checks_are_not_shipped(doc):
    games = doc["shiny"]["games"]
    assert list(games) == fake.GAMES
    assert games["red-blue"] == {"shiny": False}
    hgss = games["heartgold-soulsilver"]
    assert hgss["base"] == 8192 and hgss["best"] == "masuda"
    masuda = next(m for m in hgss["methods"] if m["id"] == "masuda")
    assert masuda == {"id": "masuda", "name": "Masuda Method", "plain": "p", "detail": "d", "rolls": 5}


def test_charm_ships_its_extra_rolls_and_how(doc):
    xy = doc["shiny"]["games"]["x-y"]
    assert xy["charm"] == {"extra": 2, "how": "Complete the National Pokedex."}
    assert "charm" not in doc["shiny"]["games"]["gold-silver"]


def test_fixed_odds_steps_and_approx_ship_as_written(doc):
    games = doc["shiny"]["games"]
    radar = next(m for m in games["x-y"]["methods"] if m["id"] == "poke-radar")
    assert radar["one_in"] == 100 and "approx" not in radar
    dynamax = games["sword-shield"]["methods"][1]
    assert (dynamax["one_in"], dynamax["charm_one_in"]) == (300, 100)
    brilliant = games["sword-shield"]["methods"][0]
    assert brilliant["steps"][-1] == {"at": 500, "rolls": 7, "charm_rolls": 9}
    assert games["diamond-pearl"]["methods"][0]["steps"] == [{"at": 10, "one_in": 6200}, {"at": 40, "one_in": 200}]


def test_locks_and_rules_fold_into_their_game(doc):
    gs = doc["shiny"]["games"]["gold-silver"]
    assert gs["rules"] == [{"id": "trades", "plain": "In-game trades are never shiny."}]
    assert gs["locks"] == {"gyarados": {"lock": "always", "encounter": "Red Gyarados, Lake of Rage"}}
    hgss = doc["shiny"]["games"]["heartgold-soulsilver"]
    assert hgss["locks"]["pichu-spiky-eared"]["needs"] == "An event Pichu"
    assert "locks" not in doc["shiny"]["games"]["x-y"] and "rules" not in doc["shiny"]["games"]["x-y"]


def test_status_ships_status_and_how(doc):
    assert doc["shiny"]["status"] == {
        "celebi": {"status": "home-reward", "how": "A made-up HOME reward."},
        "mew": {"status": "event", "how": "Events and Pokemon GO only."},
        "pikachu-cosplay": {"status": "never", "how": "Never released shiny."}}


# Checks on the hand-written files


def test_a_missing_game_fails():
    with pytest.raises(ValueError, match="x-y"):
        broken(lambda s: s["rules"].pop("x-y"))()


def test_an_unknown_game_fails():
    with pytest.raises(ValueError, match="pokemon-stadium"):
        broken(lambda s: s["rules"].update({"pokemon-stadium": s["rules"]["x-y"]}))()
    with pytest.raises(ValueError, match="pokemon-stadium"):
        broken(lambda s: s["locks"].update({"pokemon-stadium": {}}))()


def test_an_unknown_pokemon_fails():
    with pytest.raises(ValueError, match="pikachuu"):
        broken(lambda s: s["locks"]["sword-shield"].update(pikachuu=s["locks"]["sword-shield"]["pikachu"]))()
    with pytest.raises(ValueError, match="mewtwoo"):
        broken(lambda s: s["status"].update(mewtwoo=s["status"]["mew"]))()


def test_a_species_name_resolves_for_status():
    s = fake_shiny.shiny()
    s["status"]["raichu"] = {"status": "go", "how": "h", "verified": "single", "note": "n"}
    assert build(s)["shiny"]["status"]["raichu"]["status"] == "go"


def test_rolls_that_dont_match_the_written_odds_fail():
    def edit(s):
        s["rules"]["heartgold-soulsilver"]["methods"][1]["odds"] = 2048  # the reroll-only count, not 5 rolls
    with pytest.raises(ValueError, match="masuda.*2048"):
        broken(edit)()

    def edit_step(s):
        s["rules"]["sword-shield"]["methods"][0]["steps"][1]["charm_odds"] = 400
    with pytest.raises(ValueError, match="brilliant"):
        broken(edit_step)()


@pytest.mark.parametrize("level", [None, "true", "datamined", True])
def test_verified_must_be_an_allowed_level(level):
    def edit(s):
        s["locks"]["gold-silver"]["gyarados"]["verified"] = level
    with pytest.raises(ValueError, match="verified"):
        broken(edit)()


@pytest.mark.parametrize("where", ["method", "lock", "rule", "status", "charm", "game"])
def test_every_entry_needs_a_note(where):
    def edit(s):
        {"method": lambda: s["rules"]["x-y"]["methods"][0],
         "lock": lambda: s["locks"]["sword-shield"]["pikachu"],
         "rule": lambda: s["locks"]["gold-silver"]["_rules"][0],
         "status": lambda: s["status"]["mew"],
         "charm": lambda: s["rules"]["x-y"]["charm"],
         "game": lambda: s["rules"]["red-blue"]}[where]().pop("note")
    with pytest.raises(ValueError, match="note"):
        broken(edit)()


def test_a_method_needs_plain_and_detail_lines():
    with pytest.raises(ValueError, match="plain"):
        broken(lambda s: s["rules"]["x-y"]["methods"][0].pop("plain"))()
    with pytest.raises(ValueError, match="detail"):
        broken(lambda s: s["rules"]["x-y"]["methods"][0].pop("detail"))()


def test_a_method_has_exactly_one_kind_of_odds():
    with pytest.raises(ValueError, match="one of"):
        broken(lambda s: s["rules"]["x-y"]["methods"][0].update(one_in=10))()
    with pytest.raises(ValueError, match="one of"):
        broken(lambda s: s["rules"]["x-y"]["methods"][0].pop("rolls"))()


def test_charm_odds_need_a_game_with_a_charm():
    with pytest.raises(ValueError, match="charm"):
        broken(lambda s: s["rules"]["heartgold-soulsilver"]["methods"][1].update(charm_rolls=7))()


def test_best_names_one_of_the_methods():
    with pytest.raises(ValueError, match="best"):
        broken(lambda s: s["rules"]["x-y"].update(best="chain-fishing"))()


def test_lock_and_status_values_are_checked():
    with pytest.raises(ValueError, match="sometimes"):
        broken(lambda s: s["locks"]["sword-shield"]["pikachu"].update(lock="sometimes"))()
    with pytest.raises(ValueError, match="rare"):
        broken(lambda s: s["status"]["mew"].update(status="rare"))()


def test_a_game_without_shinies_has_no_locks():
    with pytest.raises(ValueError, match="red-blue"):
        broken(lambda s: s["locks"].update({"red-blue": {"mew": dict(s["status"]["mew"], lock="never",
                                                                     encounter="e")}}))()


def test_a_never_shiny_status_cant_be_shiny_somewhere():
    def edit(s):
        s["status"]["pikachu"] = {"status": "never", "how": "h", "verified": "single", "note": "n"}
    with pytest.raises(ValueError, match="pikachu"):  # Sword / Shield's wild Pikachu can be shiny (partial lock)
        broken(edit)()


# Hunt: the Shiny Hunt counter's odds by count and state (an optional field on a method)

HUNT_OPTS = dict(count="chain", count_label="Chain", per="encounter", verified="datamine", note="n")


def hunt(**kw):
    return dict(HUNT_OPTS, **kw)


def method_of(doc, game, id):
    return next(m for m in doc["shiny"]["games"][game]["methods"] if m["id"] == id)


def test_hunt_ships_without_its_notes_and_the_section_says_its_version(doc):
    assert doc["shiny"]["hunt_schema"] == 1
    assert method_of(doc, "x-y", "poke-radar")["hunt"] == {
        "count": "chain", "count_label": "Chain", "per": "patch", "per_label": "Per shaking patch.",
        "by_count": [{"from": 0, "rolls": 1, "charm_rolls": 3},
                     {"from": 1, "one_in": {"start": 8100, "per_count": -200}}, {"from": 40, "one_in": 100}]}
    assert "hunt" not in method_of(doc, "x-y", "wild")


def test_hunt_formula_by_count():
    radar = fake_shiny.RULES["diamond-pearl"]["methods"][0]["hunt"]
    one_in = lambda c: bc.hunt_one_in(8192, radar, c)
    assert one_in(0) == pytest.approx(8192)           # the first Radar use is a normal encounter
    assert [one_in(c) for c in (1, 15, 25, 39, 40, 999)] == [8000, 5200, 3200, 400, 200, 200]


def test_hunt_charm_helps_only_where_a_segment_says_so():
    radar = fake_shiny.RULES["x-y"]["methods"][2]["hunt"]
    assert round(bc.hunt_one_in(4096, radar, 0, charm=True), 1) == 1365.7
    assert bc.hunt_one_in(4096, radar, 39, charm=True) == 300 and bc.hunt_one_in(4096, radar, 40, charm=True) == 100


def test_hunt_below_the_first_count_has_no_odds():
    brilliant = fake_shiny.RULES["sword-shield"]["methods"][0]["hunt"]
    assert bc.hunt_one_in(4096, brilliant, 0) is None   # no Brilliant appears before the first KO
    assert bc.hunt_one_in(4096, brilliant, 1) == bc.odds(4096, 2)
    assert round(bc.hunt_one_in(4096, brilliant, 700, charm=True), 1) == 455.6


def test_hunt_rolls_can_grow_per_count():
    fishing = hunt(by_count=[{"from": 0, "rolls": {"start": 1, "per_count": 2}, "charm_rolls": {"start": 3, "per_count": 2}},
                             {"from": 20, "rolls": 41, "charm_rolls": 43}])
    assert bc.hunt_one_in(4096, fishing, 7) == bc.odds(4096, 15)
    assert bc.hunt_one_in(4096, fishing, 25) == bc.odds(4096, 41)
    assert bc.hunt_one_in(4096, fishing, 19, charm=True) == bc.odds(4096, 41)
    assert bc.hunt_one_in(4096, fishing, 20, charm=True) == bc.odds(4096, 43)


def test_hunt_count_wraps():
    sos = hunt(wrap=256, by_count=[{"from": 0, "rolls": 1}, {"from": 31, "rolls": 13}])
    assert bc.hunt_one_in(4096, sos, 255) == bc.odds(4096, 13)
    assert bc.hunt_one_in(4096, sos, 256) == bc.odds(4096, 1)   # Sun / Moon's chain is a byte
    assert bc.hunt_one_in(4096, sos, 300) == bc.odds(4096, 13)


def test_hunt_states_add_rolls():
    combo = hunt(by_count=[{"from": 0, "rolls": 1, "charm_rolls": 3}, {"from": 31, "rolls": 12, "charm_rolls": 14}],
                 states=[{"id": "lure", "name": "Lure", "default": "off",
                          "options": [{"id": "off", "name": "No Lure"}, {"id": "on", "name": "Lure on", "add_rolls": 1}]}])
    assert bc.hunt_one_in(4096, combo, 31) == bc.odds(4096, 12)
    assert bc.hunt_one_in(4096, combo, 31, charm=True, states={"lure": "on"}) == bc.odds(4096, 15)
    research = hunt(by_count=[{"from": 0, "rolls": 26, "charm_rolls": 29}],
                    states=[{"id": "research", "name": "Research", "default": "none",
                             "options": [{"id": "none", "name": "Below 10", "charm_add_rolls": 1},
                                         {"id": "level-10", "name": "Level 10", "add_rolls": 1},
                                         {"id": "perfect", "name": "Perfect", "add_rolls": 3}]}])
    assert bc.hunt_one_in(4096, research, 0) == bc.odds(4096, 26)
    assert bc.hunt_one_in(4096, research, 0, charm=True) == bc.odds(4096, 30)   # the charm means level 10 already
    assert round(bc.hunt_one_in(4096, research, 0, charm=True, states={"research": "perfect"}), 1) == 128.5


DEXNAV = {"level_max": 999, "level_per_count": 1,
          "points": [{"from": 0, "start": 0, "per_level": 6}, {"from": 101, "start": 400, "per_level": 2},
                     {"from": 201, "start": 600, "per_level": 1}],
          "points_per_chance": 100, "chance_in": 10000, "checks": 1, "charm_checks": 3,
          "boost_checks": 4, "boost_every": 5, "boost_chance": 0.04,
          "chain_bonus": [{"at": 49, "checks": 5}, {"at": 99, "checks": 10}], "rolls": 1, "charm_rolls": 3}


@pytest.mark.parametrize("level,chain,charm,one_in", [
    (0, 0, False, 4096), (0, 99, True, 1365.7), (16, 0, False, 2776.9), (50, 0, True, 595.5), (100, 0, False, 1064.0),
    (200, 0, True, 307.1), (999, 0, False, 476.5), (999, 0, True, 173.2), (999, 4, False, 121.7), (999, 9, True, 84.2),
    (999, 49, False, 62.0), (999, 49, True, 50.6), (999, 99, False, 41.7), (999, 99, True, 36.3), (1500, 99, True, 36.3)])
def test_hunt_dexnav_matches_the_research_table(level, chain, charm, one_in):
    dexnav = hunt(dexnav=DEXNAV)
    assert round(bc.hunt_one_in(4096, dexnav, chain, charm=charm, level=level), 1) == one_in


def test_a_good_hunt_with_states_and_dexnav_builds():
    def edit(s):
        s["rules"]["x-y"]["methods"][0]["hunt"] = hunt(by_count=[{"from": 0, "rolls": 1, "charm_rolls": 3}],
                                                     states=[{"id": "s", "name": "S", "default": "a",
                                                              "options": [{"id": "a", "name": "A"},
                                                                          {"id": "b", "name": "B", "add_rolls": 2,
                                                                           "first_guaranteed": True}]}])
        s["rules"]["x-y"]["methods"][1]["hunt"] = hunt(dexnav=DEXNAV)
    s = fake_shiny.shiny()
    edit(s)
    assert build(s)["shiny"]["games"]["x-y"]["methods"][1]["hunt"]["dexnav"] == DEXNAV


def xy_radar(s):
    return s["rules"]["x-y"]["methods"][2]["hunt"]


@pytest.mark.parametrize("edit,match", [
    (lambda s: xy_radar(s).pop("note"), "note"),
    (lambda s: xy_radar(s).update(verified="maybe"), "verified"),
    (lambda s: xy_radar(s).update(per="week"), "per"),
    (lambda s: xy_radar(s).update(count="steps"), "count"),
    (lambda s: xy_radar(s).pop("count_label"), "count_label"),
    (lambda s: xy_radar(s)["by_count"].reverse(), "from"),
    (lambda s: xy_radar(s)["by_count"].clear(), "by_count"),
    (lambda s: xy_radar(s)["by_count"][0].update(one_in=50), "one of"),
    (lambda s: xy_radar(s)["by_count"][2].update(one_in={"start": 100, "per_count": -1}), "last"),
    (lambda s: xy_radar(s)["by_count"][1].update(one_in={"start": 8100, "per_count": -300}), "one_in"),
    (lambda s: xy_radar(s).update(wrap=0), "wrap"),
    (lambda s: xy_radar(s).update(dexnav=DEXNAV), "one of"),
    (lambda s: s["rules"]["diamond-pearl"]["methods"][0]["hunt"]["by_count"][0].update(charm_rolls=3), "charm"),
    (lambda s: s["rules"]["x-y"]["methods"][1]["hunt"].update(
        states=[{"id": "s", "name": "S", "default": "x", "options": [{"id": "a", "name": "A"}]}]), "default"),
    (lambda s: s["rules"]["x-y"]["methods"][1]["hunt"].update(
        states=[{"id": "s", "name": "S", "default": "a", "options": [{"id": "a", "name": "A", "add_rolls": -1}]}]),
     "add_rolls"),
    (lambda s: s["rules"]["x-y"]["methods"][2]["hunt"].update(
        states=[{"id": "s", "name": "S", "default": "a", "options": [{"id": "a", "name": "A"}]}]), "states"),
    (lambda s: s["rules"]["diamond-pearl"]["methods"][0]["steps"][0].update(one_in=6000), "step 0"),
    (lambda s: s["rules"]["sword-shield"]["methods"][0]["steps"][0].update(at=0), "step 0"),
    (lambda s: s["rules"]["x-y"]["methods"][1].update(hunt=hunt(dexnav={"checks": 1})), "dexnav"),
])
def test_a_bad_hunt_fails(edit, match):
    with pytest.raises(ValueError, match=match):
        broken(edit)()
