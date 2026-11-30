"""The catch.json about to be committed: known catch facts hold (the daily job runs this before committing)."""
import json, os, pathlib
import pytest
import build_catch as bc
import build_forms as bf

CATCH_JSON = pathlib.Path(os.environ.get("CATCH_JSON", pathlib.Path(__file__).parent.parent / "catch.json"))


FORMS_JSON = pathlib.Path(os.environ.get("FORMS_JSON", pathlib.Path(__file__).parent.parent / "forms.json"))


@pytest.fixture(scope="module")
def doc():
    return json.loads(CATCH_JSON.read_text())


@pytest.fixture(scope="module")
def forms():
    return json.loads(FORMS_JSON.read_text())


def test_shape_and_pinned_sources(doc):
    assert doc["schema"] == 1
    assert doc["sources"] == {"pokeapi": bf.POKEAPI, "pokedextracker": bf.TRACKER}
    assert set(doc["games"]) == {g for g in bf.GAMES if g != "home"}  # keys are written sorted
    assert set(doc["shiny"]) == {"games", "status", "hunt_schema"} and set(doc["shiny"]["games"]) == set(doc["games"])
    assert doc["shiny"]["hunt_schema"] == bc.HUNT_SCHEMA == 1
    assert len(doc["pk"]) == len(set(doc["pk"])) and len(doc["pk"]) > 1000


def test_every_index_resolves(doc):
    for game, g in doc["games"].items():
        assert g["src"] == ("pokeapi" if game in bc.POKEAPI_GAMES else "pokedextracker")
        listed = [i for ps in g["a"].values() for i in ps]
        assert set(g["a"]) <= set(bc.ORDER) and len(listed) == len(set(listed))
        assert all(0 <= i < len(doc["pk"]) for i in listed)
        full = (1 << len(g["v"])) - 1
        for r in g["en"]:
            assert 0 <= r[0] < len(doc["pk"]) and 0 <= r[1] < len(doc["loc"]) and 0 < r[-1] <= full
            if g["src"] == "pokeapi":
                assert len(r) == 8 and 0 <= r[2] < len(doc["m"]) and 0 <= r[6] < len(doc["cs"]) and r[4] <= r[5]
            else:
                assert len(r) == 3
        caught = {doc["pk"][r[0]] for r in g["en"]}
        assert {p for p, s in bc.availability(doc, game).items() if s == "c"} == caught
    assert all(0 <= x < len(doc["c"]) for cs in doc["cs"] for x in cs)


def test_every_game_has_plenty_of_encounters(doc):
    for game, g in doc["games"].items():
        assert len({r[0] for r in g["en"]}) >= 100, game


def test_pikachu_in_viridian_forest_in_red_and_blue(doc):
    forest = [e for e in bc.encounters(doc, "red-blue", "pikachu") if e["place"] == "Viridian Forest"]
    assert forest == [{"place": "Viridian Forest", "method": "Walking in tall grass or a cave", "chance": 5, "min": 3,
                       "max": 5, "conditions": [], "versions": ["red", "blue"]}]


def test_hoothoot_comes_out_at_night_in_diamond_and_pearl(doc):
    rows = bc.encounters(doc, "diamond-pearl", "hoothoot")
    assert rows and all("At night" in e["conditions"] for e in rows)


def test_dunsparce_swarms_in_gold_and_silver(doc):
    assert any("During a swarm" in e["conditions"] for e in bc.encounters(doc, "gold-silver", "dunsparce"))


def test_version_exclusives(doc):
    assert {tuple(e["versions"]) for e in bc.encounters(doc, "red-blue", "ekans")} == {("red",)}
    assert {tuple(e["versions"]) for e in bc.encounters(doc, "scarlet-violet", "larvitar")} == {("scarlet",)}


def test_tracker_games(doc):
    assert "Santalune Forest" in [e["place"] for e in bc.encounters(doc, "x-y", "pikachu")]
    assert any(e["place"].startswith("South Province Area") for e in bc.encounters(doc, "scarlet-violet", "pawmi"))
    assert bc.availability(doc, "sword-shield").get("pidgey") is None  # not in Sword / Shield


def test_evolve_breed_and_transfer_only(doc):
    assert bc.availability(doc, "yellow")["raichu"] == "e" and bc.availability(doc, "red-blue")["charizard"] == "e"
    assert bc.availability(doc, "x-y")["pichu"] == "b" and bc.availability(doc, "gold-silver")["pichu"] == "b"
    assert bc.availability(doc, "x-y")["mew"] == "x"
    assert bc.availability(doc, "scarlet-violet")["mew"] == "ev"
    assert "crobat" not in bc.availability(doc, "red-blue")  # a Gen 2 evolution


# The shiny section (hand-written rules, locks and statuses)


def method(doc, game, id):
    return next(m for m in doc["shiny"]["games"][game]["methods"] if m["id"] == id)


def lock(doc, game, key):
    return doc["shiny"]["games"][game].get("locks", {}).get(key)


def test_gen_1_has_no_shinies(doc):
    assert doc["shiny"]["games"]["red-blue"] == {"shiny": False} == doc["shiny"]["games"]["yellow"]


def test_gen_4_masuda_is_5_rolls(doc):
    for game in ("diamond-pearl", "platinum", "heartgold-soulsilver"):
        m = method(doc, game, "masuda")
        assert doc["shiny"]["games"][game]["base"] == 8192 and m["rolls"] == 5
        assert round(bc.odds(8192, m["rolls"]), 1) == 1638.8


def test_legends_za_shiny_charm_is_3_extra_rolls(doc):
    za = doc["shiny"]["games"]["legends-za"]
    assert za["charm"]["extra"] == 3
    assert round(bc.odds(za["base"], method(doc, "legends-za", "wild")["charm_rolls"])) == 1024


def test_charm_only_eggs_are_2_rolls_from_x_y_on_and_3_only_in_black_2_white_2(doc):
    for game in ("x-y", "omega-ruby-alpha-sapphire", "sun-moon", "ultra-sun-ultra-moon", "sword-shield",
                 "brilliant-diamond-shining-pearl", "scarlet-violet"):
        assert method(doc, game, "eggs")["charm_rolls"] == 2, game
    assert method(doc, "black-2-white-2", "eggs")["charm_rolls"] == 3


def test_unsettled_odds_are_flagged_approx_and_settled_ones_are_not(doc):
    assert method(doc, "ultra-sun-ultra-moon", "ultra-wormhole")["approx"] is True
    assert "approx" not in method(doc, "x-y", "poke-radar")
    assert "approx" not in method(doc, "brilliant-diamond-shining-pearl", "poke-radar")
    assert "approx" not in method(doc, "omega-ruby-alpha-sapphire", "dexnav")
    underground = method(doc, "brilliant-diamond-shining-pearl", "grand-underground")
    assert not any(s.get("approx") for s in underground["steps"])
    assert underground["steps"][-1] == {"when": "Diglett bonus", "rolls": 2}


def test_confidence_upgrades_in_the_hand_written_files():
    rules = bc.load_shiny()["rules"]
    m = lambda game, id: next(x for x in rules[game]["methods"] if x["id"] == id)
    for game, id in [("black-2-white-2", "eggs"), ("legends-arceus", "research"), ("legends-arceus", "mass-outbreak"),
                     ("legends-arceus", "massive-mass-outbreak"), ("x-y", "friend-safari"), ("x-y", "poke-radar"),
                     ("brilliant-diamond-shining-pearl", "poke-radar"),
                     ("brilliant-diamond-shining-pearl", "grand-underground"), ("x-y", "eggs"),
                     ("omega-ruby-alpha-sapphire", "eggs"), ("sun-moon", "eggs"), ("ultra-sun-ultra-moon", "eggs")]:
        assert m(game, id)["verified"] == "datamine", (game, id)


# The Shiny Hunt counter's odds (each count-driven or state-driven method's `hunt`)


def hunt(doc, game, id):
    return method(doc, game, id)["hunt"]


def one_in(doc, game, id, count=0, **kw):
    return bc.hunt_one_in(doc["shiny"]["games"][game]["base"], hunt(doc, game, id), count, **kw)


HUNTED = [("diamond-pearl", "poke-radar"), ("platinum", "poke-radar"), ("x-y", "poke-radar"),
          ("x-y", "chain-fishing"), ("x-y", "horde"), ("omega-ruby-alpha-sapphire", "chain-fishing"),
          ("omega-ruby-alpha-sapphire", "horde"), ("omega-ruby-alpha-sapphire", "dexnav"), ("sun-moon", "sos"),
          ("ultra-sun-ultra-moon", "sos"), ("lets-go-pikachu-lets-go-eevee", "catch-combo"),
          ("lets-go-pikachu-lets-go-eevee", "catch-combo-lure"), ("sword-shield", "brilliant"),
          ("brilliant-diamond-shining-pearl", "poke-radar"), ("brilliant-diamond-shining-pearl", "grand-underground"),
          ("legends-arceus", "research"), ("legends-arceus", "mass-outbreak"),
          ("legends-arceus", "massive-mass-outbreak"), ("scarlet-violet", "outbreak"),
          ("scarlet-violet", "sparkling-power"), ("scarlet-violet", "outbreak-sparkling"), ("legends-za", "hyperspace")]


def test_every_count_or_state_driven_method_has_a_hunt(doc):
    for game, id in HUNTED:
        h = hunt(doc, game, id)
        assert h["count"] in bc.HUNT_COUNTS and h["per"] in bc.HUNT_PER and h["count_label"], (game, id)
        assert "note" not in h and "verified" not in h
    for game, g in doc["shiny"]["games"].items():
        for m in g.get("methods", []):
            if any("at" in s for s in m.get("steps", [])):
                assert "hunt" in m, (game, m["id"])


def test_methods_stay_as_installed_apps_read_them(doc):
    """No method was merged or split: Let's Go keeps its Lure methods, Scarlet / Violet its outbreak-sparkling."""
    ids = lambda game: [m["id"] for m in doc["shiny"]["games"][game]["methods"]]
    assert ids("lets-go-pikachu-lets-go-eevee") == ["wild", "lure", "catch-combo", "catch-combo-lure", "gifts-trades"]
    assert ids("scarlet-violet") == ["wild", "masuda", "eggs", "outbreak", "sparkling-power", "outbreak-sparkling",
                                     "tera-raid"]
    assert method(doc, "scarlet-violet", "outbreak-sparkling")["charm_rolls"] == 8
    assert method(doc, "x-y", "poke-radar")["one_in"] == 100


def test_gen_4_poke_radar_by_chain(doc):
    for game in ("diamond-pearl", "platinum"):
        assert method(doc, game, "poke-radar")["steps"][0]["at"] >= 1   # chain 0 makes no shiny patch
        assert one_in(doc, game, "poke-radar", 0) == pytest.approx(8192)
        assert [one_in(doc, game, "poke-radar", c) for c in (1, 15, 25, 39, 40, 999)] == [8000, 5200, 3200, 400, 200, 200]
        assert hunt(doc, game, "poke-radar")["per"] == "patch" and hunt(doc, game, "poke-radar")["per_label"]


def test_x_y_poke_radar_by_chain_ignores_the_charm(doc):
    assert one_in(doc, "x-y", "poke-radar", 0) == pytest.approx(4096)
    assert round(one_in(doc, "x-y", "poke-radar", 0, charm=True), 1) == 1365.7
    assert [one_in(doc, "x-y", "poke-radar", c, charm=True) for c in (1, 20, 39, 40, 60)] == [7900, 4100, 300, 100, 100]
    assert hunt(doc, "x-y", "poke-radar")["per"] == "patch"


BDSP_RADAR = [4096, 3855, 3640, 3449, 3277, 3121, 2979, 2849, 2731, 2621, 2521, 2427, 2341, 2259, 2185, 2114, 2048, 1986,
              1927, 1872, 1820, 1771, 1724, 1680, 1638, 1598, 1560, 1524, 1489, 1456, 1310, 1285, 1260, 1236, 1213,
              1192, 993, 799, 400, 200, 99]


def test_bdsp_poke_radar_full_table(doc):
    for c, n in enumerate(BDSP_RADAR):
        assert one_in(doc, "brilliant-diamond-shining-pearl", "poke-radar", c) == n, c
        assert one_in(doc, "brilliant-diamond-shining-pearl", "poke-radar", c, charm=True) == n, c
    assert one_in(doc, "brilliant-diamond-shining-pearl", "poke-radar", 41) == 99


def test_bdsp_grand_underground_diglett_is_2_rolls(doc):
    assert one_in(doc, "brilliant-diamond-shining-pearl", "grand-underground") == pytest.approx(4096)
    assert one_in(doc, "brilliant-diamond-shining-pearl", "grand-underground",
                  states={"diglett": "on"}) == bc.odds(4096, 2)


def test_chain_fishing_by_hook(doc):
    for game in ("x-y", "omega-ruby-alpha-sapphire"):
        f = lambda c, charm=False: one_in(doc, game, "chain-fishing", c, charm=charm)
        assert f(0) == pytest.approx(4096) and f(7) == bc.odds(4096, 15) and f(19) == bc.odds(4096, 39)
        assert round(f(20), 1) == 100.4 and round(f(50, True), 1) == 95.7
        assert hunt(doc, game, "chain-fishing")["per"] == "hook"


def test_hordes_are_5_tries_per_horde(doc):
    for game in ("x-y", "omega-ruby-alpha-sapphire"):
        m = method(doc, game, "horde")
        assert (m["rolls"], m["charm_rolls"]) == (5, 15)
        assert round(one_in(doc, game, "horde"), 1) == 819.6 and round(one_in(doc, game, "horde", charm=True), 1) == 273.5
        assert hunt(doc, game, "horde")["per"] == "horde"


@pytest.mark.parametrize("level,chain,charm,n", [(0, 0, False, 4096), (100, 0, False, 1064.0), (100, 0, True, 380.9),
                                                 (999, 0, False, 476.5), (999, 4, True, 84.2), (999, 49, False, 62.0),
                                                 (999, 99, False, 41.7), (999, 99, True, 36.3), (50, 99, True, 171.9)])
def test_dexnav_by_search_level_and_chain(doc, level, chain, charm, n):
    assert round(one_in(doc, "omega-ruby-alpha-sapphire", "dexnav", chain, charm=charm, level=level), 1) == n


def test_dexnav_steps_give_the_charm_figure_too(doc):
    last = method(doc, "omega-ruby-alpha-sapphire", "dexnav")["steps"][-1]
    assert (last["one_in"], last["charm_one_in"]) == (41.7, 36.3)


def test_sos_by_chain_and_sun_moon_wraps(doc):
    for game in ("sun-moon", "ultra-sun-ultra-moon"):
        f = lambda c, charm=False: one_in(doc, game, "sos", c, charm=charm)
        assert f(10) == pytest.approx(4096) and f(11) == bc.odds(4096, 5) and f(30, True) == bc.odds(4096, 11)
        assert f(31, True) == bc.odds(4096, 15) and hunt(doc, game, "sos")["per"] == "ally"
    assert hunt(doc, "sun-moon", "sos")["wrap"] == 256 and "wrap" not in hunt(doc, "ultra-sun-ultra-moon", "sos")
    assert one_in(doc, "sun-moon", "sos", 256) == pytest.approx(4096)
    assert one_in(doc, "ultra-sun-ultra-moon", "sos", 256) == bc.odds(4096, 13)


def test_lets_go_combo_with_a_lure_toggle(doc):
    g = "lets-go-pikachu-lets-go-eevee"
    assert one_in(doc, g, "catch-combo", 10) == pytest.approx(4096)
    assert one_in(doc, g, "catch-combo", 31) == bc.odds(4096, 12)
    assert one_in(doc, g, "catch-combo", 31, charm=True, states={"lure": "on"}) == bc.odds(4096, 15)
    assert one_in(doc, g, "catch-combo-lure", 31, charm=True) == bc.odds(4096, 15)   # the Lure is on by default
    assert hunt(doc, g, "catch-combo")["by_count"] == hunt(doc, g, "catch-combo-lure")["by_count"]


def test_sword_shield_brilliant_needs_a_ko(doc):
    assert method(doc, "sword-shield", "brilliant")["steps"][0]["at"] == 1
    assert one_in(doc, "sword-shield", "brilliant", 0) is None
    assert one_in(doc, "sword-shield", "brilliant", 1) == bc.odds(4096, 2)
    assert [round(one_in(doc, "sword-shield", "brilliant", c, charm=True), 1) for c in (499, 500)] == [512.4, 455.6]
    assert hunt(doc, "sword-shield", "brilliant")["per"] == "brilliant"


def test_scarlet_violet_outbreak_count_plus_sparkling_power(doc):
    f = lambda id, c, **kw: one_in(doc, "scarlet-violet", id, c, **kw)
    assert [f("outbreak", c) for c in (29, 30, 59, 60)] == [bc.odds(4096, r) for r in (1, 2, 2, 3)]
    assert round(f("outbreak", 60, charm=True, states={"sparkling": "3"}), 1) == 512.4
    assert f("outbreak", 30, states={"sparkling": "1"}) == bc.odds(4096, 3)
    assert f("outbreak-sparkling", 60, charm=True) == f("outbreak", 60, charm=True, states={"sparkling": "3"})
    assert f("sparkling-power", 0, charm=True) == bc.odds(4096, 6)


def test_legends_arceus_research_and_outbreak_states(doc):
    f = lambda id, **kw: one_in(doc, "legends-arceus", id, **kw)
    assert f("mass-outbreak", states={"research": "level-10"}) == bc.odds(4096, 27)
    assert f("massive-mass-outbreak", states={"research": "level-10"}) == bc.odds(4096, 14)
    assert f("mass-outbreak", charm=True) == bc.odds(4096, 30)   # the charm means level 10 already
    assert round(f("mass-outbreak", charm=True, states={"research": "perfect"}), 1) == 128.5
    assert round(f("massive-mass-outbreak", charm=True, states={"research": "perfect"}), 1) == 216.1
    assert round(f("research", charm=True, states={"research": "perfect"}), 1) == 585.6
    whens = [s["when"] for s in method(doc, "legends-arceus", "mass-outbreak")["steps"]]
    assert whens == ["No research bonus", "Research level 10", "Perfect entry"]
    assert method(doc, "legends-arceus", "mass-outbreak")["steps"][1] == {"when": "Research level 10", "rolls": 27,
                                                                         "charm_rolls": 30}


def test_legends_za_level_3_flags_a_guaranteed_first_shiny(doc):
    levels = next(s for s in hunt(doc, "legends-za", "hyperspace")["states"] if s["id"] == "sparkling")
    by_id = {o["id"]: o for o in levels["options"]}
    assert by_id["3"]["first_guaranteed"] is True and not by_id["2"].get("first_guaranteed")
    assert one_in(doc, "legends-za", "hyperspace", charm=True, states={"sparkling": "3"}) == bc.odds(4096, 7)


def test_red_gyarados_is_always_shiny(doc):
    for game in ("gold-silver", "crystal", "heartgold-soulsilver"):
        assert lock(doc, game, "gyarados")["lock"] == "always", game


def test_snacksworth_legendaries_are_locked_in_scarlet_violet(doc):
    for key in ("lugia", "ho-oh", "kyurem", "necrozma"):
        assert lock(doc, "scarlet-violet", key)["lock"] == "never", key


def test_arceus_can_be_shiny_in_bdsp_with_legends_arceus_save_data(doc):
    arceus = lock(doc, "brilliant-diamond-shining-pearl", "arceus")
    assert arceus["lock"] == "open" and "Legends: Arceus" in arceus["needs"]
    assert lock(doc, "legends-arceus", "arceus")["lock"] == "never"


def test_shiny_statuses(doc):
    status = doc["shiny"]["status"]
    assert status["keldeo"]["status"] == "home-reward" and status["meloetta"]["status"] == "home-reward"
    assert status["victini"]["status"] == "never" and status["mew"]["status"] == "event"


def test_sword_shield_alola_gifts_are_left_out(doc):
    # PKHeX lists these as locked gifts, but no in-game source was found (user decision 2026-11-17).
    for key in ("rowlet", "litten", "popplio", "raichu-alola", "vulpix-alola", "exeggutor-alola"):
        assert lock(doc, "sword-shield", key) is None, key


def test_every_shiny_entry_resolves_and_ships_no_notes(doc, forms):
    known = set(doc["pk"]) | bc.form_keys(FORMS_JSON)
    for game, g in doc["shiny"]["games"].items():
        if g == {"shiny": False}:
            continue
        ids = [m["id"] for m in g["methods"]]
        assert g["best"] in ids and len(ids) == len(set(ids)) and g["base"] in (8192, 4096)
        for m in g["methods"]:
            assert m["plain"] and m["detail"] and m["name"]
            assert len([k for k in ("rolls", "one_in", "steps") if k in m]) == 1, (game, m["id"])
        for key, e in g.get("locks", {}).items():
            assert key in known, (game, key)
            assert e["lock"] in bc.LOCKS and e["encounter"]
        assert all(r["id"] and r["plain"] for r in g.get("rules", []))
    for key, e in doc["shiny"]["status"].items():
        assert key in known or key in forms["species"] or any(p.startswith(key + "-") for p in doc["pk"]), key
        assert e["status"] in bc.STATUSES and e["how"]
    text = json.dumps(doc["shiny"])
    assert '"note"' not in text and '"verified"' not in text


# The catch locks are the per-encounter source; forms.json's shiny lists must stay in step with them.

# Form-dex forms the catch files lock in a game that forms/shiny_locks.json doesn't list for it, with why.
NOT_IN_FORMS = {
    ("scarlet-violet", "growlithe-hisui"): "eggs can be shiny, so the form isn't locked in the game",
    ("scarlet-violet", "meowth-galar"): "eggs can be shiny, so the form isn't locked in the game",
}


def test_every_forms_lock_is_a_lock_in_the_catch_files(doc, forms):
    for key, games in forms["shiny"]["locked"].items():
        for game in games:
            assert (lock(doc, game, key) or {}).get("lock") == "never", (game, key)


def test_a_form_dex_form_locked_in_a_game_is_locked_in_forms_too(doc, forms):
    # Alternate forms only: forms.json doesn't list every per-game lock of a species' default form (Rayquaza in
    # OR / AS, say); the catch files do.
    tracked = {f["k"] for sp in forms["species"].values() for f in sp["forms"][1:]}
    missing = []
    for game, g in doc["shiny"]["games"].items():
        for key, e in g.get("locks", {}).items():
            in_forms = key in forms["shiny"]["never"] or game in forms["shiny"]["locked"].get(key, [])
            if e["lock"] == "never" and key in tracked and not in_forms and (game, key) not in NOT_IN_FORMS:
                missing.append((game, key))
    assert not missing
    for game, key in NOT_IN_FORMS:  # each allowed difference is still real
        assert lock(doc, game, key)["lock"] == "never" and game not in forms["shiny"]["locked"].get(key, [])
    # The gaps the shiny research found in forms/shiny_locks.json, now filled.
    assert "scarlet-violet" in forms["shiny"]["locked"]["meloetta-aria"]
    for key in ("keldeo-ordinary", "keldeo-resolute"):
        assert {"sword-shield", "legends-za"} <= set(forms["shiny"]["locked"][key])


def test_never_shiny_forms_are_never_shiny_anywhere(doc, forms):
    never = set(forms["shiny"]["never"])
    for game, g in doc["shiny"]["games"].items():
        for key, e in g.get("locks", {}).items():
            assert not (key in never and e["lock"] in bc.SHINY_ABLE), (game, key)


def test_never_shiny_species_match_forms_never_list(doc, forms):
    never = set(forms["shiny"]["never"])
    species_never = {k for k, e in doc["shiny"]["status"].items() if e["status"] == "never"}
    for s in species_never:  # every form of a never-shiny species is in forms.json's never list
        keys = [f["k"] for f in forms["species"][s]["forms"]] if s in forms["species"] else [s]
        assert set(keys) <= never, s
    for key in never:  # and a default form there belongs to a never-shiny species
        owner = next((s for s, sp in forms["species"].items() if key in [f["k"] for f in sp["forms"]]), key)
        default = owner not in forms["species"] or forms["species"][owner]["forms"][0]["k"] == key
        assert not default or owner in species_never, key
