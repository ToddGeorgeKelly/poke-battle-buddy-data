"""The places.json about to be committed, and the region tables behind it, against catch.json."""
import json, os, pathlib
import pytest
import build_places as bp

ROOT = pathlib.Path(__file__).parent.parent
PLACES_JSON = pathlib.Path(os.environ.get("PLACES_JSON", ROOT / "places.json"))
CATCH_JSON = pathlib.Path(os.environ.get("CATCH_JSON", ROOT / "catch.json"))


@pytest.fixture(scope="module")
def doc():
    return json.loads(PLACES_JSON.read_text())


@pytest.fixture(scope="module")
def source():
    return bp.load()


@pytest.fixture(scope="module")
def kanto(source):
    return source["kanto"]


@pytest.fixture(scope="module")
def catch():
    return json.loads(CATCH_JSON.read_text())


def names_in(catch, games):
    """Every catch.json place name used by any of the games."""
    return {catch["loc"][r[1]] for g in games for r in catch["games"][g]["en"]}


@pytest.fixture(scope="module")
def catch_names(kanto, catch):
    return names_in(catch, kanto["games"])


def test_the_published_file_matches_a_fresh_build(doc, source):
    assert doc == bp.build(source, built=doc["built"])


def test_kanto_table_has_no_errors(kanto):
    assert bp.check("kanto", kanto) == []


def test_kanto_covers_the_kanto_games_and_the_johto_games_post_game(doc):
    assert doc["schema"] == 1
    assert doc["regions"]["kanto"]["games"] == ["red-blue", "yellow", "firered-leafgreen",
                                                "lets-go-pikachu-lets-go-eevee", "gold-silver", "crystal",
                                                "heartgold-soulsilver"]


def test_routes_1_to_25_exist_and_19_to_21_are_sea(kanto):
    for n in range(1, 26):
        p = kanto["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == ("sea" if n in (19, 20, 21) else "route")
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Kanto_Route_{n}"


def test_the_ten_towns_and_the_plateau_are_towns(kanto):
    towns = {i for i, p in kanto["places"].items() if p["k"] == "town"}
    assert towns == {"pallet-town", "viridian-city", "pewter-city", "cerulean-city", "vermilion-city",
                     "lavender-town", "celadon-city", "saffron-city", "fuchsia-city", "cinnabar-island",
                     "indigo-plateau"}


def test_every_url_is_a_bulbapedia_wiki_page(kanto):
    for i, p in kanto["places"].items():
        assert p["url"].startswith("https://bulbapedia.bulbagarden.net/wiki/"), i


def test_every_catch_name_maps_to_a_place_on_one_of_its_games_maps(source, catch):
    unmapped = []
    for game in sorted({g for r in source.values() for g in r["games"]}):
        maps = [r for r in source.values() if game in r["games"]]
        for n in sorted(names_in(catch, [game])):
            if not any(n in r["alias"] or bp.skipped(n, r.get("skip", {})) for r in maps):
                unmapped.append((game, n))
    assert unmapped == []


def test_every_alias_is_a_real_catch_name(kanto, catch_names):
    assert sorted(set(kanto["alias"]) - catch_names) == []


def test_every_skip_entry_is_still_in_catch_json(kanto, catch_names):
    stale = [s for s in kanto["skip"] if not any(bp.skipped(n, {s: ""}) for n in catch_names)]
    assert stale == []


def test_no_alias_is_a_sevii_name(kanto):
    assert [n for n in kanto["alias"] if bp.skipped(n, kanto["skip"])] == []
    sevii = ("One Island", "Two Island", "Three Is", "Four Island", "Five Is", "Six Island", "Seven Island",
             "Chamber", "Tanoby", "Mount Ember", "Altering Cave", "Lost Cave", "Icefall Cave")
    assert [n for n in kanto["alias"] if any(s in n for s in sevii)] == []


@pytest.mark.parametrize("name, place", [
    ("Road 1", "route-1"), ("Route 1", "route-1"), ("Road 2 (north, towards Pewter City)", "route-2"),
    ("Road 2 (south, towards Viridian City)", "route-2"), ("Mount Moon (B2F)", "mt-moon"), ("Mt. Moon", "mt-moon"),
    ("Digletts Cave", "digletts-cave"), ("Diglett's Cave", "digletts-cave"), ("Pokemon Mansion (B1F)", "pokemon-mansion"),
    ("Pokémon Mansion", "pokemon-mansion"), ("Safari Zone (Area 1, east)", "safari-zone"),
    ("Victory Road 2 (3F)", "victory-road"), ("Cerulean City Trade", "cerulean-city"),
    ("Saffron City Fighting Dojo Gift", "fighting-dojo"), ("Revive Dome Fossil in Cinnabar Island Research Lab", "cinnabar-lab"),
    ("Pokemon Center (Road 3)", "route-3"), ("S.S. Anne dock", "vermilion-city"), ("S.S. Anne", "ss-anne"),
    ("Celadon City Prize Corner", "celadon-game-corner"), ("Silph Co. Gift", "silph-co"),
    ("Victory Road 1 (2F)", "victory-road"), ("Mount Moon Square", "mt-moon"), ("Pewter Museum of Science", "pewter-city"),
    ("Saffron City Magnet Train Station", "saffron-city"), ("Silph Co.", "silph-co")])
def test_known_names_map_to_the_right_place(kanto, name, place):
    assert kanto["alias"][name] == place


def test_junk_and_sevii_names_stay_unmapped(kanto):
    for n in ("1091", "Roaming Kanto", "One Island", "Lost Cave (room 3)", "Tanoby Ruins", "Altering Cave (A)"):
        assert n not in kanto["alias"] and bp.skipped(n, kanto["skip"]), n


def test_buildings_sit_in_their_towns(kanto):
    inside = {i: p["in"] for i, p in kanto["places"].items() if "in" in p}
    assert inside["pokemon-tower"] == "lavender-town" and inside["silph-co"] == "saffron-city"
    assert inside["pokemon-mansion"] == "cinnabar-island" and inside["ss-anne"] == "vermilion-city"


# MARK: Sevii Islands (FR / LG's second map)

@pytest.fixture(scope="module")
def sevii(source):
    return source["sevii"]


def test_sevii_table_has_no_errors(sevii):
    assert bp.check("sevii", sevii) == []


def test_sevii_is_only_for_firered_leafgreen(doc):
    assert doc["regions"]["sevii"]["games"] == ["firered-leafgreen"]


def test_every_name_kanto_skips_as_sevii_maps_to_a_sevii_place(kanto, sevii, catch_names):
    sevii_names = {n for n in catch_names if bp.skipped(n, kanto["skip"])} - {"1091", "Roaming Kanto"}
    assert sorted(n for n in sevii_names if n not in sevii["alias"]) == []


def test_every_sevii_alias_is_a_real_catch_name(sevii, catch_names):
    assert sorted(set(sevii["alias"]) - catch_names) == []


def test_no_catch_name_is_on_both_maps(kanto, sevii):
    assert sorted(set(kanto["alias"]) & set(sevii["alias"])) == []


def test_the_seven_islands_are_towns_joined_only_by_ferry(sevii):
    towns = ["one-island", "two-island", "three-island", "four-island", "five-island", "six-island", "seven-island"]
    assert all(sevii["places"][t]["k"] == "town" for t in towns)
    ferried = {t for pair in sevii["ferry"] for t in pair}
    assert set(towns) <= ferried


@pytest.mark.parametrize("name, place", [
    ("One Island", "one-island"), ("Kindle Road", "kindle-road"), ("Mount Ember Summit", "mt-ember"),
    ("Mount Ember (B3F)", "mt-ember"), ("Icefall Cave (waterfall)", "icefall-cave"), ("Lost Cave (room 10)", "lost-cave"),
    ("Altering Cave (A)", "altering-cave"), ("Viapos Chamber", "tanoby-ruins"), ("Monean Chamber", "tanoby-ruins"),
    ("Three Isle Port", "three-isle-port"), ("Navel Rock", "navel-rock"), ("Birth Island", "birth-island")])
def test_known_sevii_names_map_to_the_right_place(sevii, name, place):
    assert sevii["alias"][name] == place


# MARK: Johto (G/S, Crystal and HG/SS; their Kanto rows go on Kanto's map)

@pytest.fixture(scope="module")
def johto(source):
    return source["johto"]


@pytest.fixture(scope="module")
def johto_names(johto, catch):
    return names_in(catch, johto["games"])


def test_johto_table_has_no_errors(johto):
    assert bp.check("johto", johto) == []


def test_johto_covers_the_three_johto_games(doc):
    assert doc["regions"]["johto"]["games"] == ["gold-silver", "crystal", "heartgold-soulsilver"]


def test_johto_routes_26_to_48_exist_and_40_41_are_sea(johto):
    for n in range(26, 49):
        p = johto["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == ("sea" if n in (40, 41) else "route")
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/{'Kanto' if n <= 28 else 'Johto'}_Route_{n}"


def test_the_ten_johto_towns_are_towns(johto):
    towns = {i for i, p in johto["places"].items() if p["k"] == "town"}
    assert towns == {"new-bark-town", "cherrygrove-city", "violet-city", "azalea-town", "goldenrod-city",
                     "ecruteak-city", "olivine-city", "cianwood-city", "mahogany-town", "blackthorn-city"}


def test_every_johto_alias_is_a_real_catch_name(johto, johto_names):
    assert sorted(set(johto["alias"]) - johto_names) == []


def test_every_johto_skip_entry_is_still_in_catch_json(johto, johto_names):
    stale = [s for s in johto["skip"] if not any(bp.skipped(n, {s: ""}) for n in johto_names)]
    assert stale == []


def test_no_catch_name_is_on_both_johto_and_kanto(johto, kanto):
    assert sorted(set(johto["alias"]) & set(kanto["alias"])) == []


@pytest.mark.parametrize("name, place", [
    ("Road 29", "route-29"), ("Road 26", "route-26"), ("Road 28", "route-28"), ("Road 47", "route-47"),
    ("Road 47 (inside cave)", "route-47"), ("Road 47 (cave gate)", "cliff-edge-gate"),
    ("Embedded Tower (Kyogre’s room)", "embedded-tower"), ("Safari Zone Gate", "safari-zone-gate"),
    ("Safari Zone Wetland", "safari-zone"), ("Mount Silver (top)", "mt-silver"), ("Mount Silver (1F top)", "mt-silver"),
    ("Tohjo Falls", "tohjo-falls"), ("Bell Tower (roof)", "bell-tower"), ("Burned Tower (B1F)", "burned-tower"),
    ("Sprout Tower (3F)", "sprout-tower"), ("Slowpoke Well (B1F)", "slowpoke-well"), ("Team Rocket HQ", "team-rocket-hq"),
    ("Goldenrod City Game Corner", "goldenrod-game-corner"), ("Goldenrod City (Bill's house)", "goldenrod-city"),
    ("Violet City (Southwest House)", "violet-city"), ("Pokemon Center (Cianwood City)", "cianwood-city"),
    ("Ruins of Alph (interior C)", "ruins-of-alph"), ("Dark Cave (Blackthorn City entrance)", "dark-cave"),
    ("Mount Mortar (Upper Cave)", "mt-mortar"), ("Whirl Islands (B3F)", "whirl-islands"), ("Dragon's Den", "dragons-den"),
    ("Ice Path (B2F)", "ice-path"), ("Lake of Rage", "lake-of-rage"), ("National Park", "national-park"),
    ("Ilex Forest", "ilex-forest"), ("Union Cave (B2F)", "union-cave")])
def test_known_johto_names_map_to_the_right_place(johto, name, place):
    assert johto["alias"][name] == place


def test_junk_and_off_map_names_stay_unmapped(johto):
    for n in ("1093", "Wandert durch Johto", "Sinjoy Ruins", "Nacrene City (Dye's House)", "Unknown Area; all bugs"):
        assert n not in johto["alias"] and bp.skipped(n, johto["skip"]), n


def test_johto_buildings_sit_in_their_towns(johto):
    inside = {i: p["in"] for i, p in johto["places"].items() if "in" in p}
    assert inside == {"sprout-tower": "violet-city", "slowpoke-well": "azalea-town",
                      "goldenrod-game-corner": "goldenrod-city", "burned-tower": "ecruteak-city",
                      "team-rocket-hq": "mahogany-town"}


def test_route_28_and_mt_silver_join_johto_through_the_league_gate(johto):
    links = {frozenset(l[:2]) for l in johto["links"]}
    assert frozenset(("route-26", "league-gate")) in links and frozenset(("league-gate", "route-28")) in links
    assert frozenset(("route-28", "mt-silver")) in links


# MARK: Hoenn (R/S, Emerald and OR/AS on one map; places only some of them have stay unlit in the others)

HOENN_GAMES = ["ruby-sapphire", "emerald", "omega-ruby-alpha-sapphire"]
HOENN_SEA = {105, 106, 107, 108, 109} | set(range(124, 135))


@pytest.fixture(scope="module")
def hoenn(source):
    return source["hoenn"]


@pytest.fixture(scope="module")
def hoenn_names(hoenn, catch):
    return names_in(catch, hoenn["games"])


def test_hoenn_table_has_no_errors(hoenn):
    assert bp.check("hoenn", hoenn) == []


def test_hoenn_covers_the_three_hoenn_games(doc):
    assert doc["regions"]["hoenn"]["games"] == HOENN_GAMES


def test_hoenn_routes_101_to_134_exist_and_every_sea_route_is_drawn(hoenn):
    for n in range(101, 135):
        p = hoenn["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == ("sea" if n in HOENN_SEA else "route")
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Hoenn_Route_{n}"
        assert "at" in p


def test_the_sixteen_hoenn_towns_are_towns(hoenn):
    towns = {i for i, p in hoenn["places"].items() if p["k"] == "town"}
    assert towns == {"littleroot-town", "oldale-town", "petalburg-city", "rustboro-city", "dewford-town",
                     "slateport-city", "mauville-city", "verdanturf-town", "fallarbor-town", "lavaridge-town",
                     "fortree-city", "lilycove-city", "mossdeep-city", "sootopolis-city", "pacifidlog-town",
                     "ever-grande-city"}


def test_places_only_some_hoenn_games_have_are_on_the_map(hoenn):
    for i in ("battle-frontier", "artisan-cave", "desert-underpass", "altering-cave", "mirage-tower", "magma-hideout",
              "sea-mauville", "battle-resort", "nameless-cavern", "crescent-isle", "fabled-cave", "gnarled-den",
              "pathless-plain", "trackless-forest", "scorched-slab"):
        assert i in hoenn["places"], i


def test_every_hoenn_alias_is_a_real_catch_name(hoenn, hoenn_names):
    assert sorted(set(hoenn["alias"]) - hoenn_names) == []


def test_every_hoenn_skip_entry_is_still_in_catch_json(hoenn, hoenn_names):
    stale = [s for s in hoenn["skip"] if not any(bp.skipped(n, {s: ""}) for n in hoenn_names)]
    assert stale == []


@pytest.mark.parametrize("name, place", [
    ("Road 101", "route-101"), ("Route 101", "route-101"), ("Road 124 (underwater)", "route-124"),
    ("Route 134", "route-134"), ("Petalburg Woods", "petalburg-woods"), ("Granite Cave (B2F)", "granite-cave"),
    ("Granite Cave", "granite-cave"), ("Meteor Falls (back/small room)", "meteor-falls"),
    ("Mount Pyre (summit)", "mt-pyre"), ("Mt. Pyre", "mt-pyre"), ("Sky Pillar Apex", "sky-pillar"),
    ("Sky Pillar", "sky-pillar"), ("Cave of Origin (B1F)", "cave-of-origin"), ("Shoal Cave (low-tide)", "shoal-cave"),
    ("Weather Institute (Road 119)", "weather-institute"), ("Gift in Weather Institute", "weather-institute"),
    ("Safari Zone (NE/acro bike area)", "safari-zone"), ("Safari Zone - North West", "safari-zone"),
    ("Hoenn Battle Frontier", "battle-frontier"), ("Artisan Cave", "artisan-cave"),
    ("Desert Underpass", "desert-underpass"), ("Altering Cave", "altering-cave"), ("Mirage Tower", "mirage-tower"),
    ("Magma Hideout", "magma-hideout"), ("Team Aqua Hideout", "aqua-hideout"), ("Aqua Hideout", "aqua-hideout"),
    ("Victory Road (B1F)", "victory-road"), ("Mossdeep City (Steven's house)", "mossdeep-city"),
    ("Gift from Steven in Mossdeep City", "mossdeep-city"), ("Hatch from Egg in Lavaridge Town", "lavaridge-town"),
    ("From Professor Birch in Route 101", "route-101"), ("Revive from Old Amber", "rustboro-city"),
    ("Revive Root Fossil", "rustboro-city"), ("Gift in Southern Island", "southern-island"),
    ("Sea Mauville", "sea-mauville"), ("Abandoned Ship", "abandoned-ship"), ("Nameless Cavern", "nameless-cavern"),
    ("Crescent Isle", "crescent-isle"), ("Battle Resort", "battle-resort"), ("Scorched Slab", "scorched-slab"),
    ("New Mauville (entrance)", "new-mauville"), ("Island Cave", "island-cave"), ("Seafloor Cavern", "seafloor-cavern")])
def test_known_hoenn_names_map_to_the_right_place(hoenn, name, place):
    assert hoenn["alias"][name] == place


def test_junk_and_placeless_hoenn_names_stay_unmapped(hoenn):
    for n in ("1089", "Roaming Hoenn", "Marine Cave", "Terra Cave", "Mirage Cave", "Mirage Forest", "Mirage Mountain",
              "Mirage Area", "Soaring in the Sky", "Faraway Island", "Navel Rock", "Birth Island"):
        assert n not in hoenn["alias"] and bp.skipped(n, hoenn["skip"]), n


def test_hoenn_buildings_sit_in_their_towns_or_places(hoenn):
    inside = {i: p["in"] for i, p in hoenn["places"].items() if "in" in p}
    assert inside == {"aqua-hideout": "lilycove-city", "cave-of-origin": "sootopolis-city",
                      "magma-hideout": "jagged-pass", "artisan-cave": "battle-frontier",
                      "magma-hideout-lilycove": "lilycove-city"}


@pytest.mark.parametrize("game, name, place", [
    # Ruby's Team Magma Hideout is on Lilycove's coast, where Sapphire's (and Emerald's) Aqua Hideout is; from
    # Emerald on it's in Jagged Pass.
    ("ruby-sapphire", "Team Magma Hideout", "magma-hideout-lilycove"),
    ("ruby-sapphire", "Team Aqua Hideout", "aqua-hideout"),
    ("emerald", "Team Magma Hideout", "magma-hideout"), ("emerald", "Magma Hideout", "magma-hideout"),
    ("omega-ruby-alpha-sapphire", "Magma Hideout", "magma-hideout"),
    ("omega-ruby-alpha-sapphire", "Aqua Hideout", "aqua-hideout"),
    # R/S/E's Mirage Island is off Route 130; in OR/AS the name means the roaming Mirage spots, so no place.
    ("ruby-sapphire", "Mirage Island", "mirage-island"), ("emerald", "Mirage Island", "mirage-island"),
    ("omega-ruby-alpha-sapphire", "Mirage Island", None)])
def test_shared_hoenn_names_go_to_each_games_own_place(hoenn, game, name, place):
    assert bp.place_for(hoenn, game, name) == place


def test_every_game_alias_is_a_real_catch_name_of_its_game(source, catch):
    stale = [(rid, g, n) for rid, r in source.items() for g, names in r.get("game_alias", {}).items()
             for n in names if n not in names_in(catch, [g])]
    assert stale == []


def test_hoenn_sea_loop_runs_slateport_to_pacifidlog_to_ever_grande(hoenn):
    links = {frozenset(l[:2]) for l in hoenn["links"]}
    chain = ["slateport-city", "route-134", "route-133", "route-132", "pacifidlog-town", "route-131", "route-130",
             "route-129", "route-128", "ever-grande-city"]
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_hoenn_islands_reached_by_boat_or_soaring_are_ferried(hoenn):
    ferried = {t for pair in hoenn["ferry"] for t in pair}
    assert {"southern-island", "battle-frontier", "battle-resort", "crescent-isle", "fabled-cave", "gnarled-den",
            "nameless-cavern", "pathless-plain", "trackless-forest"} <= ferried


# MARK: Sinnoh (D/P, Platinum and BD/SP on one map; Legends: Arceus's Hisui isn't this map)

SINNOH_GAMES = ["diamond-pearl", "platinum", "brilliant-diamond-shining-pearl"]
SINNOH_SEA = {218, 219, 220, 223, 230}


@pytest.fixture(scope="module")
def sinnoh(source):
    return source["sinnoh"]


@pytest.fixture(scope="module")
def sinnoh_names(sinnoh, catch):
    return names_in(catch, sinnoh["games"])


def test_sinnoh_table_has_no_errors(sinnoh):
    assert bp.check("sinnoh", sinnoh) == []


def test_sinnoh_covers_the_three_sinnoh_games_but_not_legends_arceus(doc):
    assert doc["regions"]["sinnoh"]["games"] == SINNOH_GAMES
    assert [i for i, r in doc["regions"].items() if "legends-arceus" in r["games"]] == ["hisui"]  # its own map


def test_sinnoh_routes_201_to_230_exist_and_every_sea_route_is_drawn(sinnoh):
    for n in range(201, 231):
        p = sinnoh["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == ("sea" if n in SINNOH_SEA else "route")
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Sinnoh_Route_{n}"
        assert "at" in p


def test_the_sinnoh_towns_the_league_and_the_battle_zone_areas_are_towns(sinnoh):
    towns = {i for i, p in sinnoh["places"].items() if p["k"] == "town"}
    assert towns == {"twinleaf-town", "sandgem-town", "jubilife-city", "canalave-city", "oreburgh-city",
                     "floaroma-town", "eterna-city", "hearthome-city", "solaceon-town", "veilstone-city",
                     "pastoria-city", "celestic-town", "snowpoint-city", "sunyshore-city", "pokemon-league",
                     "fight-area", "survival-area", "resort-area"}


def test_places_only_some_sinnoh_games_have_are_on_the_map(sinnoh):
    for i in ("stark-mountain", "route-225", "route-230", "resort-area", "distortion-world", "turnback-cave",
              "pal-park", "flower-paradise", "hall-of-origin", "newmoon-island", "fullmoon-island"):
        assert i in sinnoh["places"], i


def test_every_sinnoh_alias_is_a_real_catch_name(sinnoh, sinnoh_names):
    assert sorted(set(sinnoh["alias"]) - sinnoh_names) == []


def test_every_sinnoh_skip_entry_is_still_in_catch_json(sinnoh, sinnoh_names):
    stale = [s for s in sinnoh["skip"] if not any(bp.skipped(n, {s: ""}) for n in sinnoh_names)]
    assert stale == []


@pytest.mark.parametrize("name, place", [
    ("Road 201", "route-201"), ("Route 201", "route-201"), ("Route 201 - PokeRadar", "route-201"),
    ("Road 204 (north, towards Floaroma Town)", "route-204"), ("Route 204: South - Surf", "route-204"),
    ("Road 210 (west, towards Celestic Town)", "route-210"), ("Route 212: North - Honey Tree (Rare)", "route-212"),
    ("Route 219 - Surf", "route-219"), ("Road 226", "route-226"), ("Route 226 (Island House)", "route-226"),
    ("Route 230 - Swarm", "route-230"), ("Twinleaf Town - Surf", "twinleaf-town"), ("Canalave City", "canalave-city"),
    ("Eterna City (west gate)", "eterna-city"), ("Eterna City Condominiums", "eterna-city"),
    ("Hearthome City (west gate)", "hearthome-city"), ("Oreburgh Mining Museum", "oreburgh-city"),
    ("Oreburgh City (Gift - Revive Skull Fossil)", "oreburgh-city"), ("Snowpoint City (Northwest House)", "snowpoint-city"),
    ("Floaroma Town (Gift - Have a Pokémon Let's Go Savefile)", "floaroma-town"), ("Veilstone City", "veilstone-city"),
    ("Sinnoh League", "pokemon-league"), ("Pokemon League - Surf", "pokemon-league"),
    ("Mount Coronet (1F Road 207)", "mt-coronet"), ("Mt. Coronet: Snow Area (Night)", "mt-coronet"),
    ("Mount Coronet (exterior blizzard)", "mt-coronet"), ("Spear Pillar", "spear-pillar"),
    ("Hall of Origin", "hall-of-origin"), ("Distortion World", "distortion-world"),
    ("Oreburgh Gate (B1F)", "oreburgh-gate"), ("Oreburgh Gate: B1F - Surf", "oreburgh-gate"),
    ("Oreburgh mine (1F)", "oreburgh-mine"), ("Oreburgh Mine: B1F", "oreburgh-mine"),
    ("Ravaged Path - Surf", "ravaged-path"), ("Floaroma Meadow - Honey Tree", "floaroma-meadow"),
    ("Valley Windworks - Swarm", "valley-windworks"), ("Fuego Ironworks", "fuego-ironworks"),
    ("Eterna Forest (Night)", "eterna-forest"), ("Old Chateau (2F private room)", "old-chateau"),
    ("Old Chateau: Dining Room", "old-chateau"), ("Wayward Cave (B1F)", "wayward-cave"),
    ("Wayward Cave: 1F", "wayward-cave"), ("Lost Tower (5F)", "lost-tower"), ("Lost Tower: 3F (Night)", "lost-tower"),
    ("Solaceon Ruins (B4F D)", "solaceon-ruins"), ("Solaceon Ruins", "solaceon-ruins"),
    ("Trophy Garden: Daily Pokemon", "trophy-garden"), ("Great Marsh Area 3", "great-marsh"),
    ("Great Marsh: Area 1 - Super Rod", "great-marsh"), ("Great Marsh: Daily Binocular Pokemon", "great-marsh"),
    ("Lake Verity (before Galactic intervention)", "lake-verity"), ("Lake Verity - Surf", "lake-verity"),
    ("Lake Valor", "lake-valor"), ("Lake Valor Cavern", "valor-cavern"), ("Lake Valor: Cave", "valor-cavern"),
    ("Lake Acuity Cavern", "acuity-cavern"), ("Lake Acuity: Cave", "acuity-cavern"),
    ("Acuity Lakefront (Night)", "acuity-lakefront"), ("Valor Lakefront", "valor-lakefront"),
    ("Snowpoint Temple (B5F)", "snowpoint-temple"), ("Snowpoint Temple: 1F", "snowpoint-temple"),
    ("Iron Island (B2F left)", "iron-island"), ("Iron Island area", "iron-island"),
    ("Iron Island: Outside - Surf", "iron-island"), ("Iron Island (Gift - From Riley)", "iron-island"),
    ("Newmoon Island", "newmoon-island"), ("Sendoff Spring (Night)", "sendoff-spring"),
    ("Turnback Cave (pillar 2)", "turnback-cave"), ("Turnback Cave: Past 3rd Pillar Room", "turnback-cave"),
    ("Maniac Tunnel (26+ different Unown caught)", "ruin-maniac-cave"),
    ("Ruin Maniac Cave (0–9 different Unown caught)", "ruin-maniac-cave"), ("Ruins Maniac's Cave", "ruin-maniac-cave"),
    ("Ruins Maniac's Cave: Valor Lakefront", "ruin-maniac-cave"), ("Victory Road (inside exit)", "victory-road"),
    ("Victory Road: Nat Dex Area B1F - Surf", "victory-road"), ("Flower Paradise", "flower-paradise"),
    ("Resort Area - Surf", "resort-area"), ("Stark Mountain (Heatran Chamber)", "stark-mountain"),
    ("Stark Mountain: Deepest", "stark-mountain"), ("Stark Mountain - PokeRadar", "stark-mountain")])
def test_known_sinnoh_names_map_to_the_right_place(sinnoh, name, place):
    assert sinnoh["alias"][name] == place


def test_junk_grand_underground_and_ramanas_park_names_stay_unmapped(sinnoh, sinnoh_names):
    for n in ("1092", "Roaming Sinnoh", "Sinnoh (Roaming)", "Grand Underground: Big Bluff Cavern (Beginning)",
              "Grand Underground: Whiteout Cave (Rare Spawn)", "Ramanas Park: Kanto Room", "Ramanas Park: Soul Room"):
        assert n not in sinnoh["alias"] and bp.skipped(n, sinnoh["skip"]), n
    underground = [n for n in sinnoh_names if n.startswith(("Grand Underground", "Ramanas Park"))]
    assert underground and all(bp.skipped(n, sinnoh["skip"]) for n in underground)


def test_sinnoh_buildings_sit_in_their_towns_or_places(sinnoh):
    inside = {i: p["in"] for i, p in sinnoh["places"].items() if "in" in p}
    assert inside == {"old-chateau": "eterna-forest", "snowpoint-temple": "snowpoint-city",
                      "acuity-cavern": "lake-acuity", "valor-cavern": "lake-valor",
                      "hall-of-origin": "spear-pillar", "distortion-world": "spear-pillar",
                      "iron-island": "canalave-city", "victory-road": "pokemon-league",
                      "oreburgh-mine": "oreburgh-city", "lost-tower": "route-209", "trophy-garden": "route-212",
                      "ruin-maniac-cave": "route-214", "turnback-cave": "sendoff-spring"}


def test_sinnoh_main_road_runs_twinleaf_to_the_league(sinnoh):
    links = {frozenset(l[:2]) for l in sinnoh["links"]}
    chain = ["twinleaf-town", "route-201", "sandgem-town", "route-202", "jubilife-city", "route-203",
             "oreburgh-gate", "oreburgh-city", "route-207", "mt-coronet", "route-208", "hearthome-city", "route-212",
             "pastoria-city", "route-213", "valor-lakefront", "route-222", "sunyshore-city", "route-223",
             "pokemon-league"]
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_the_battle_zone_loops_fight_area_to_survival_area_to_resort_area(sinnoh):
    links = {frozenset(l[:2]) for l in sinnoh["links"]}
    loop = ["fight-area", "route-225", "survival-area", "route-226", "route-228", "route-229", "route-230",
            "fight-area"]
    for a, b in zip(loop, loop[1:]):
        assert frozenset((a, b)) in links, (a, b)
    assert {frozenset(("route-226", "route-227")), frozenset(("route-227", "stark-mountain")),
            frozenset(("route-229", "resort-area"))} <= links


def test_sinnoh_islands_reached_by_boat_are_ferried(sinnoh):
    # Iron Island is a tag beside Canalave instead, like the lake caverns.
    ferried = {t for pair in sinnoh["ferry"] for t in pair}
    assert {"fullmoon-island", "newmoon-island", "fight-area"} <= ferried


# MARK: Unova (Black/White and Black 2/White 2 on one map)

UNOVA_GAMES = ["black-white", "black-2-white-2"]
UNOVA_SEA = {17, 21}


@pytest.fixture(scope="module")
def unova(source):
    return source["unova"]


@pytest.fixture(scope="module")
def unova_names(unova, catch):
    return names_in(catch, unova["games"])


def test_unova_table_has_no_errors(unova):
    assert bp.check("unova", unova) == []


def test_unova_covers_black_white_and_black_2_white_2(doc):
    assert doc["regions"]["unova"]["games"] == UNOVA_GAMES


def test_unova_routes_1_to_23_exist_and_the_sea_routes_are_sea(unova):
    for n in range(1, 24):
        p = unova["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == ("sea" if n in UNOVA_SEA else "route")
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Unova_Route_{n}"
        assert "at" in p


def test_the_unova_towns_and_the_league_are_towns(unova):
    towns = {i for i, p in unova["places"].items() if p["k"] == "town"}
    assert towns == {"nuvema-town", "accumula-town", "striaton-city", "nacrene-city", "castelia-city",
                     "nimbasa-city", "driftveil-city", "mistralton-city", "icirrus-city", "opelucid-city",
                     "lacunosa-town", "undella-town", "black-city-white-forest", "anville-town", "aspertia-city",
                     "virbank-city", "floccesy-town", "lentimas-town", "humilau-city", "pokemon-league"}


def test_black_city_and_white_forest_are_one_spot(unova):
    p = unova["places"]["black-city-white-forest"]
    assert p["n"] == "Black City / White Forest" and "at" in p
    assert not {"black-city", "white-forest"} & set(unova["places"])


def test_places_only_one_unova_pair_has_are_on_the_map(unova):
    for i in ("aspertia-city", "virbank-city", "floccesy-town", "floccesy-ranch", "virbank-complex",
              "castelia-sewers", "relic-passage", "lentimas-town", "reversal-mountain", "strange-house",
              "humilau-city", "seaside-cave", "nature-preserve", "underground-ruins", "clay-tunnel",
              "route-19", "route-20", "route-21", "route-22", "route-23",
              "cold-storage", "challengers-cave", "liberty-garden", "trial-chamber", "ns-castle"):
        assert i in unova["places"], i


def test_every_unova_alias_is_a_real_catch_name(unova, unova_names):
    assert sorted(set(unova["alias"]) - unova_names) == []


def test_every_unova_skip_entry_is_still_in_catch_json(unova, unova_names):
    stale = [s for s in unova["skip"] if not any(bp.skipped(n, {s: ""}) for n in unova_names)]
    assert stale == []


@pytest.mark.parametrize("name, place", [
    ("Road 1", "route-1"), ("Road 10 (Victory Road gate)", "route-10"), ("Road 17", "route-17"),
    ("Road 23", "route-23"), ("Route 2 (Hidden Grotto)", "route-2"), ("Route 13 (Hidden Grotto – Giant Chasm)", "route-13"),
    ("Route 6 (Hidden Grotto – Mistralton Cave)", "route-6"), ("Weather Institute (Road 6)", "route-6"),
    ("Nuvema Town", "nuvema-town"), ("Accumula Town", "accumula-town"), ("Nacrene City (dyes-house)", "nacrene-city"),
    ("Nacrene City (west gate)", "nacrene-city"), ("Nacrene Museum", "nacrene-museum"),
    ("Game Freak HQ 1F (Castelia City)", "castelia-city"), ("Castelia Sewers", "castelia-sewers"),
    ("Castelia Sewers (unknown area 38)", "castelia-sewers"), ("Relic Tunnel (PWT entrance)", "relic-passage"),
    ("Relic Tunnel (Castelia Sewers entrance)", "relic-passage"), ("Relic Castle (C)", "relic-castle"),
    ("Desert Resort (entrance)", "desert-resort"), ("Dreamyard (B1F)", "dreamyard"), ("Wellspring Cave", "wellspring-cave"),
    ("Pinwheel Forest (rumination-field)", "pinwheel-forest"), ("Pinwheel Forest (Hidden Grotto – Inner area)", "pinwheel-forest"),
    ("Driftveil Drawbridge", "driftveil-drawbridge"), ("Cold Storage", "cold-storage"),
    ("Chargestone Cave (B2F)", "chargestone-cave"), ("Mistralton Cave", "mistralton-cave"),
    ("Guidance Chamber", "mistralton-cave"), ("Clay Tunnel", "clay-tunnel"), ("Underground Ruins", "underground-ruins"),
    ("Rocky Mountain Room", "underground-ruins"), ("Glacier Room", "underground-ruins"), ("Iron Room", "underground-ruins"),
    ("Twist Mountain (b4f)", "twist-mountain"), ("Celestial Tower (5F)", "celestial-tower"),
    ("Dragonspiral Tower (outside)", "dragonspiral-tower"), ("Moor of Icirrus", "moor-of-icirrus"),
    ("Challengers Cave (B2F)", "challengers-cave"), ("Victory Road (unknown area 60)", "victory-road"),
    ("Victory Road 2 (unknown area 71)", "victory-road"), ("Victory Road (7F)", "victory-road"),
    ("Trial Chamber", "trial-chamber"), ("N's Castle (throne-room)", "ns-castle"), ("Village Bridge", "village-bridge"),
    ("Giant Chasm (forest cave)", "giant-chasm"), ("Giant Chasm (Hidden Grotto)", "giant-chasm"),
    ("Undella Bay", "undella-bay"), ("Abundant Shrine (Hidden Grotto – Shrine)", "abundant-shrine"),
    ("Lostlorn Forest (Hidden Grotto)", "lostlorn-forest"), ("Marvelous Bridge", "marvelous-bridge"),
    ("P2 Laboratory", "p2-laboratory"), ("Lighthouse Basement", "liberty-garden"),
    ("Floccesy Ranch (inner)", "floccesy-ranch"), ("Virbank Complex (outer)", "virbank-complex"),
    ("Reversal Mountain (unknown area 52)", "reversal-mountain"), ("Strange House (B1F)", "strange-house"),
    ("Seaside Cave (1F)", "seaside-cave"), ("Humilau City", "humilau-city"), ("Nature Sanctuary", "nature-preserve")])
def test_known_unova_names_map_to_the_right_place(unova, name, place):
    assert unova["alias"][name] == place


def test_mislabelled_unova_rows_stay_unmapped(unova):
    # Black/White's roaming Tornadus and Thundurus come through as "Team Flare Secret HQ".
    n = "Team Flare Secret HQ"
    assert n not in unova["alias"] and bp.skipped(n, unova["skip"])


def test_unova_buildings_sit_in_their_towns_or_places(unova):
    inside = {i: p["in"] for i, p in unova["places"].items() if "in" in p}
    assert inside == {"nacrene-museum": "nacrene-city", "castelia-sewers": "castelia-city",
                      "virbank-complex": "virbank-city", "underground-ruins": "clay-tunnel",
                      "trial-chamber": "victory-road",
                      "challengers-cave": "route-9", "moor-of-icirrus": "route-8",
                      "strange-house": "reversal-mountain", "ns-castle": "pokemon-league"}


def test_unova_main_road_runs_nuvema_to_the_league(unova):
    links = {frozenset(l[:2]) for l in unova["links"]}
    chain = ["nuvema-town", "route-1", "accumula-town", "route-2", "striaton-city", "route-3", "nacrene-city",
             "pinwheel-forest", "castelia-city", "route-4", "nimbasa-city", "route-5", "driftveil-drawbridge",
             "driftveil-city", "route-6", "chargestone-cave", "mistralton-city", "route-7", "twist-mountain",
             "icirrus-city", "route-8", "route-9", "opelucid-city", "route-10", "victory-road", "pokemon-league"]
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_unova_east_loops_opelucid_to_undella_to_nimbasa(unova):
    links = {frozenset(l[:2]) for l in unova["links"]}
    chain = ["opelucid-city", "route-11", "village-bridge", "route-12", "lacunosa-town", "route-13", "undella-town",
             "route-14", "black-city-white-forest", "route-15", "marvelous-bridge", "route-16", "nimbasa-city"]
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_black_2_white_2_roads_join_the_old_map(unova):
    links = {frozenset(l[:2]) for l in unova["links"]}
    for chain in (["aspertia-city", "route-19", "floccesy-town", "route-20", "virbank-city"],
                  ["route-13", "giant-chasm", "route-22", "humilau-city", "route-21", "seaside-cave", "undella-bay",
                   "undella-town"],
                  ["giant-chasm", "route-23", "victory-road"],
                  ["lentimas-town", "reversal-mountain", "undella-town"],
                  ["castelia-city", "relic-passage", "relic-castle"]):
        for a, b in zip(chain, chain[1:]):
            assert frozenset((a, b)) in links, (a, b)


def test_unova_places_reached_by_boat_plane_or_train_are_ferried(unova):
    ferried = {frozenset(pair) for pair in unova["ferry"]}
    assert {frozenset(("virbank-city", "castelia-city")), frozenset(("liberty-garden", "castelia-city")),
            frozenset(("anville-town", "nimbasa-city")), frozenset(("lentimas-town", "mistralton-city")),
            frozenset(("nature-preserve", "mistralton-city"))} <= ferried


# MARK: Kalos (X/Y)

@pytest.fixture(scope="module")
def kalos(source):
    return source["kalos"]


@pytest.fixture(scope="module")
def kalos_names(kalos, catch):
    return names_in(catch, kalos["games"])


def test_kalos_table_has_no_errors(kalos):
    assert bp.check("kalos", kalos) == []


def test_kalos_is_only_for_x_y(doc):
    # Legends: Z-A isn't a game of this map, so its rows stay unmapped.
    assert doc["regions"]["kalos"]["games"] == ["x-y"]


def test_kalos_routes_1_to_22_exist_with_spots(kalos):
    for n in range(1, 23):
        p = kalos["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == "route"
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Kalos_Route_{n}"
        assert "at" in p


def test_the_kalos_towns_and_the_league_are_towns(kalos):
    towns = {i for i, p in kalos["places"].items() if p["k"] == "town"}
    assert towns == {"vaniville-town", "aquacorde-town", "santalune-city", "lumiose-city", "camphrier-town",
                     "ambrette-town", "cyllage-city", "geosenge-town", "shalour-city", "coumarine-city",
                     "laverre-city", "dendemille-town", "anistar-city", "couriway-town", "snowbelle-city",
                     "kiloude-city", "pokemon-league"}
    assert kalos["places"]["pokemon-league"]["url"] == "https://bulbapedia.bulbagarden.net/wiki/Pokémon_League_(Kalos)"


def test_lumiose_is_the_one_big_town(kalos):
    assert [i for i, p in kalos["places"].items() if p.get("big")] == ["lumiose-city"]
    assert kalos["places"]["lumiose-city"]["big"] is True


def test_lumiose_joins_routes_4_5_13_14_and_16(kalos):
    links = {frozenset(l[:2]) for l in kalos["links"]}
    for n in (4, 5, 13, 14, 16):
        assert frozenset(("lumiose-city", f"route-{n}")) in links, n


def test_kalos_places_without_catches_are_left_off(kalos):
    for i in ("parfum-palace", "sea-spirits-den", "battle-chateau", "power-plant", "poke-ball-factory",
              "chamber-of-emptiness"):
        assert i not in kalos["places"], i


def test_every_kalos_alias_is_a_real_catch_name(kalos, kalos_names):
    assert sorted(set(kalos["alias"]) - kalos_names) == []


def test_every_kalos_skip_entry_is_still_in_catch_json(kalos, kalos_names):
    stale = [s for s in kalos["skip"] if not any(bp.skipped(n, {s: ""}) for n in kalos_names)]
    assert stale == []


def test_every_x_y_name_is_aliased_or_skipped(kalos, kalos_names):
    assert len(kalos_names) == 62
    assert sorted(n for n in kalos_names if n not in kalos["alias"] and not bp.skipped(n, kalos["skip"])) == []


@pytest.mark.parametrize("name, place", [
    ("Route 2", "route-2"), ("Route 3 - Surf", "route-3"), ("Route 7 - Interact", "route-7"),
    ("Route 8 - Fish", "route-8"), ("Route 12 - Fish", "route-12"), ("Route 22", "route-22"),
    ("Azure Bay", "azure-bay"), ("Azure Bay - Fish", "azure-bay"), ("Cyllage City - Fish", "cyllage-city"),
    ("Cyllage City - Rock Smash", "cyllage-city"), ("Glittering Cave - Rock Smash", "glittering-cave"),
    ("Lost Hotel (Tuesdays)", "lost-hotel"), ("Pokémon Village (Thursdays)", "pokemon-village"),
    ("Lumiose City - Professor Sycamore", "lumiose-city"), ("Starter Pokémon", "aquacorde-town"),
    ("Revive Archen", "fossil-lab"), ("Revive Old Amber", "fossil-lab"), ("Revive Jaw Fossil", "fossil-lab"),
    ("Friend Safari", "friend-safari"), ("Team Flare's Lab", "team-flare-secret-hq"),
    ("Santalune Forest", "santalune-forest"), ("Connecting Cave", "connecting-cave"),
    ("Reflection Cave", "reflection-cave"), ("Frost Cavern", "frost-cavern"), ("Terminus Cave", "terminus-cave"),
    ("Victory Road", "victory-road"), ("Ambrette Town", "ambrette-town"), ("Shalour City", "shalour-city"),
    ("Couriway Town", "couriway-town")])
def test_known_kalos_names_map_to_the_right_place(kalos, name, place):
    assert kalos["alias"][name] == place


def test_kalos_roaming_stays_unmapped(kalos):
    n = "Kalos (Roaming)"
    assert n not in kalos["alias"] and bp.skipped(n, kalos["skip"])


def test_kalos_buildings_sit_in_their_towns(kalos):
    inside = {i: p["in"] for i, p in kalos["places"].items() if "in" in p}
    assert inside == {"fossil-lab": "ambrette-town", "team-flare-secret-hq": "geosenge-town",
                      "friend-safari": "kiloude-city"}


def test_kalos_main_road_runs_vaniville_to_the_league(kalos):
    links = {frozenset(l[:2]) for l in kalos["links"]}
    chain = ["vaniville-town", "route-1", "aquacorde-town", "route-2", "santalune-forest", "route-3",
             "santalune-city", "route-4", "lumiose-city", "route-5", "camphrier-town", "route-7", "connecting-cave",
             "route-8", "cyllage-city", "route-10", "geosenge-town", "route-11", "reflection-cave", "shalour-city",
             "route-12", "coumarine-city", "route-13", "lumiose-city", "route-14", "laverre-city", "route-15",
             "dendemille-town", "route-17", "anistar-city", "route-18", "couriway-town", "route-19",
             "snowbelle-city", "route-21", "victory-road", "pokemon-league"]
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_kalos_side_roads(kalos):
    links = {frozenset(l[:2]) for l in kalos["links"]}
    for chain in (["route-7", "route-6"], ["route-8", "ambrette-town", "route-9", "glittering-cave"],
                  ["route-12", "azure-bay"], ["lumiose-city", "route-16", "route-15"],
                  ["route-15", "lost-hotel", "route-16"], ["dendemille-town", "frost-cavern"],
                  ["route-18", "terminus-cave"], ["snowbelle-city", "route-20", "pokemon-village"],
                  ["santalune-city", "route-22", "victory-road"]):
        for a, b in zip(chain, chain[1:]):
            assert frozenset((a, b)) in links, (a, b)


def test_kiloude_is_reached_by_train_from_lumiose(kalos):
    assert {frozenset(p) for p in kalos["ferry"]} == {frozenset(("kiloude-city", "lumiose-city"))}


# MARK: Alola (Sun/Moon and Ultra Sun/Ultra Moon on one map; four islands joined by boat)

ALOLA_GAMES = ["sun-moon", "ultra-sun-ultra-moon"]


@pytest.fixture(scope="module")
def alola(source):
    return source["alola"]


@pytest.fixture(scope="module")
def alola_names(alola, catch):
    return names_in(catch, alola["games"])


def alola_links(alola):
    return {frozenset(l[:2]) for l in alola["links"]}


def test_alola_table_has_no_errors(alola):
    assert bp.check("alola", alola) == []


def test_alola_covers_sun_moon_and_ultra_sun_ultra_moon(doc):
    assert doc["regions"]["alola"]["games"] == ALOLA_GAMES


def test_alola_routes_1_to_17_exist_with_spots(alola):
    for n in range(1, 18):
        p = alola["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == "route"
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Alola_Route_{n}"
        assert "at" in p


def test_the_alola_towns_and_the_league_are_towns(alola):
    towns = {i for i, p in alola["places"].items() if p["k"] == "town"}
    assert towns == {"iki-town", "hauoli-city", "heahea-city", "paniola-town", "konikoni-city", "malie-city",
                     "tapu-village", "po-town", "seafolk-village", "pokemon-league"}
    assert alola["places"]["hauoli-city"]["n"] == "Hau'oli City"
    assert alola["places"]["pokemon-league"]["url"] == "https://bulbapedia.bulbagarden.net/wiki/Pokémon_League_(Alola)"


def test_ultra_space_and_poke_pelago_stay_unmapped(alola, alola_names):
    for n in ("Poké Pelago", "Ultra Space Wilds", "Ultra Crater", "Ultra Deep Sea", "Ultra Desert", "Ultra Forest",
              "Ultra Jungle", "Ultra Plant", "Ultra Ruin", "Gift from Ultra Recon Squad in Ultra Megalopolis"):
        assert n in alola_names and n not in alola["alias"] and bp.skipped(n, alola["skip"]), n
    assert not {"poke-pelago", "ultra-space", "ultra-wormhole", "ultra-space-wilds", "ultra-megalopolis"} & \
        set(alola["places"])


def test_places_only_one_alola_pair_has_are_on_the_map(alola):
    # Only Ultra Sun / Ultra Moon have rows here (Sun / Moon greys them, like any place without the Pokemon), and
    # the other way round for the Altar and Secluded Shore.
    for i in ("mahalo-trail", "sandy-cave", "dividing-peak-tunnel", "ulaula-beach", "altar-of-the-sunne-moone",
              "secluded-shore"):
        assert "at" in alola["places"][i], i


def test_every_alola_alias_is_a_real_catch_name(alola, alola_names):
    assert sorted(set(alola["alias"]) - alola_names) == []


def test_every_alola_skip_entry_is_still_in_catch_json(alola, alola_names):
    stale = [s for s in alola["skip"] if not any(bp.skipped(n, {s: ""}) for n in alola_names)]
    assert stale == []


def test_every_sun_moon_and_ultra_sun_ultra_moon_name_is_aliased_or_skipped(alola, alola_names):
    assert len(alola_names) == 348
    assert sorted(n for n in alola_names if n not in alola["alias"] and not bp.skipped(n, alola["skip"])) == []


@pytest.mark.parametrize("name, place", [
    ("Route 1", "route-1"), ("Route 1 (Day)", "route-1"), ("Route 1 - Starter Pokémon", "route-1"),
    ("Iki Town - Starter Pokémon", "iki-town"), ("Route 4 (Night & SOS only)", "route-4"),
    ("Route 8 - Island Scan (Tuesday)", "route-8"), ("Route 13 - Fish Special (SOS only)", "route-13"),
    ("Route 17 (Weather SOS only)", "route-17"), ("Hau'oli City (QR Code Required)", "hauoli-city"),
    ("Hau'oli City - Surf", "hauoli-city"), ("Hau'oli Cemetery (Night)", "hauoli-cemetery"),
    ("Melemele Sea - Fish Special (Night & SOS only)", "melemele-sea"), ("Kala'e Bay - Surf", "kalae-bay"),
    ("Ten Carat Hill - Surf", "ten-carat-hill"), ("Mahalo Trail", "mahalo-trail"),
    ("Ruins of Conflict", "ruins-of-conflict"), ("Sandy Cave", "sandy-cave"),
    ("Totem Size: Heahea City", "heahea-city"), ("Paniola Town - Fish", "paniola-town"),
    ("Paniola Ranch (Day)", "paniola-ranch"), ("Brooklet Hill - Surf (Night)", "brooklet-hill"),
    ("Wela Volcano Park (SOS only)", "wela-volcano-park"), ("Lush Jungle (Weather SOS only)", "lush-jungle"),
    ("Diglett's Tunnel", "digletts-tunnel"), ("Dividing Peak Tunnel", "dividing-peak-tunnel"),
    ("Konikoni City", "konikoni-city"), ("Memorial Hill", "memorial-hill"),
    ("Akala Outskirts - Fish Special", "akala-outskirts"), ("Ruins of Life", "ruins-of-life"),
    ("Hano Beach - Shaking Grass", "hano-beach"), ("Exchange Old Amber in Route 8", "route-8"),
    ("Exchange Root in Route 8", "route-8"), ("Malie Garden (Day & Weather SOS only)", "malie-garden"),
    ("Mount Hokulani - Island Scan (Saturday)", "mount-hokulani"), ("Blush Mountain", "blush-mountain"),
    ("Secluded Shore - Surf", "secluded-shore"), ("Ula'ula Beach", "ulaula-beach"),
    ("Haina Desert (Weather SOS only)", "haina-desert"), ("Ruins of Abundance", "ruins-of-abundance"),
    ("Tapu Village (Day)", "tapu-village"), ("Thrifty Megamart (SOS only)", "thrifty-megamart"),
    ("Gift in Aether House", "aether-house"), ("Convert 10 or more Cells in Route 16", "route-16"),
    ("Ula'ula Meadow", "ulaula-meadow"), ("Lake of the Sunne", "lake-of-the-sunne-moone"),
    ("Lake of the Moone", "lake-of-the-sunne-moone"), ("Mount Lanakila (Night)", "mount-lanakila"),
    ("Seafolk Village - Fish", "seafolk-village"), ("Poni Wilds - Surf Special", "poni-wilds"),
    ("Ancient Poni Path (Day)", "ancient-poni-path"),
    ("Gift from Wicke in Aether Foundation/Ancient Poni Path", "ancient-poni-path"),
    ("Poni Breaker Coast - Surf", "poni-breaker-coast"), ("Ruins of Hope", "ruins-of-hope"),
    ("Exeggutor Island (Weather SOS only)", "exeggutor-island"), ("Vast Poni Canyon - Surf", "vast-poni-canyon"),
    ("Altar of the Sunne", "altar-of-the-sunne-moone"), ("Altar of the Moone", "altar-of-the-sunne-moone"),
    ("Poni Grove (SOS only)", "poni-grove"), ("Poni Plains - Shaking Trees", "poni-plains"),
    ("Poni Meadow (Night)", "poni-meadow"), ("Resolution Cave", "resolution-cave"), ("Poni Coast", "poni-coast"),
    ("Poni Gauntlet - Fish", "poni-gauntlet"), ("Gift from Gladion in the Aether Paradise", "aether-paradise"),
    ("Team Rocket's Castle", "aether-paradise")])
def test_known_alola_names_map_to_the_right_place(alola, name, place):
    assert alola["alias"][name] == place


def test_alola_buildings_sit_in_their_places(alola):
    inside = {i: p["in"] for i, p in alola["places"].items() if "in" in p}
    assert inside == {"aether-house": "route-15"}


def test_alola_places_without_catches_are_left_off(alola):
    for i in ("royal-avenue", "big-wave-beach", "heahea-beach", "pikachu-valley", "hano-grand-resort",
              "hokulani-observatory", "shady-house", "plains-grotto", "battle-tree", "poni-beach", "pokemon-school"):
        assert i not in alola["places"], i


@pytest.mark.parametrize("chain", [
    # Melemele
    ["ruins-of-conflict", "mahalo-trail", "iki-town", "route-1", "hauoli-city", "route-2", "route-3",
     "melemele-meadow", "seaward-cave", "kalae-bay"],
    # Akala
    ["heahea-city", "route-4", "paniola-town", "paniola-ranch", "route-5", "lush-jungle", "route-8",
     "dividing-peak-tunnel", "route-7", "route-6", "heahea-city", "digletts-tunnel", "route-9", "konikoni-city"],
    ["route-9", "memorial-hill", "akala-outskirts", "ruins-of-life"],
    # Ula'ula
    ["route-10", "malie-city", "route-11", "route-12", "route-13", "tapu-village", "route-15", "route-16",
     "ulaula-meadow", "route-17", "po-town"],
    ["route-13", "haina-desert", "ruins-of-abundance"],
    ["tapu-village", "mount-lanakila", "pokemon-league"],
    # Poni
    ["seafolk-village", "poni-wilds", "ancient-poni-path", "poni-grove", "poni-plains", "poni-coast",
     "poni-gauntlet"],
    ["ancient-poni-path", "vast-poni-canyon", "altar-of-the-sunne-moone"],
    ["ancient-poni-path", "poni-breaker-coast", "ruins-of-hope"],
    ["poni-plains", "poni-meadow", "resolution-cave"]])
def test_alola_roads_on_each_island(alola, chain):
    links = alola_links(alola)
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_alola_side_spots_hang_off_their_roads(alola):
    links = alola_links(alola)
    for a, b in (("route-1", "ten-carat-hill"), ("route-1", "melemele-sea"), ("route-2", "hauoli-cemetery"),
                 ("route-2", "berry-fields"), ("route-2", "verdant-cavern"), ("route-2", "sandy-cave"),
                 ("route-5", "brooklet-hill"), ("route-7", "wela-volcano-park"), ("heahea-city", "hano-beach"),
                 ("route-10", "mount-hokulani"), ("malie-city", "malie-garden"), ("route-12", "blush-mountain"),
                 ("route-12", "secluded-shore"), ("route-12", "ulaula-beach"), ("route-14", "thrifty-megamart"),
                 ("tapu-village", "route-14"), ("ulaula-meadow", "lake-of-the-sunne-moone")):
        assert frozenset((a, b)) in links, (a, b)


def test_alola_islands_are_joined_by_boat_not_by_lines(alola):
    ferried = {frozenset(pair) for pair in alola["ferry"]}
    assert {frozenset(("hauoli-city", "heahea-city")), frozenset(("heahea-city", "malie-city")),
            frozenset(("malie-city", "seafolk-village")), frozenset(("hauoli-city", "aether-paradise")),
            frozenset(("seafolk-village", "exeggutor-island"))} <= ferried
    islands = [{"iki-town", "hauoli-city", "kalae-bay"}, {"heahea-city", "konikoni-city", "route-8"},
               {"malie-city", "tapu-village", "po-town"}, {"seafolk-village", "poni-gauntlet"}]
    reach = {}
    for a, b, _ in alola["links"]:
        reach.setdefault(a, set()).add(b)
        reach.setdefault(b, set()).add(a)

    def island_of(start):
        seen, todo = {start}, [start]
        while todo:
            for n in reach.get(todo.pop(), ()):
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        return seen
    for k, island in enumerate(islands):
        whole = island_of(next(iter(island)))
        assert island <= whole, island
        for other in islands[k + 1:]:
            assert not other & whole, (island, other)


def test_alola_island_names_are_drawn_as_labels(alola, doc):
    assert [l["n"] for l in alola["labels"]] == ["Melemele Island", "Akala Island", "Ula'ula Island", "Poni Island"]
    assert doc["regions"]["alola"]["labels"] == alola["labels"]


# MARK: Galar (Sword/Shield on one map; main Galar, the Isle of Armor and the Crown Tundra as three blocks joined by
# train)

GALAR_TOWNS = {"postwick", "wedgehurst", "motostoke", "turffield", "hulbury", "stow-on-side", "ballonlea",
               "hammerlocke", "circhester", "spikemuth", "wyndon", "freezington"}
WILD_AREA = ["meetup-spot", "rolling-fields", "dappled-grove", "watchtower-ruins", "west-lake-axewell",
             "east-lake-axewell", "axews-eye", "south-lake-miloch", "giants-seat", "north-lake-miloch",
             "motostoke-riverbank", "bridge-field", "stony-wilderness", "dusty-bowl", "giants-mirror",
             "hammerlocke-hills", "giants-cap", "lake-of-outrage"]
ISLE_OF_ARMOR = ["fields-of-honor", "soothing-wetlands", "forest-of-focus", "challenge-beach",
                 "brawlers-cave", "challenge-road", "courageous-cavern", "loop-lagoon", "training-lowlands",
                 "warm-up-tunnel", "potbottom-desert", "workout-sea", "stepping-stone-sea", "insular-sea",
                 "honeycalm-sea", "honeycalm-island"]
CROWN_TUNDRA = ["slippery-slope", "max-lair", "freezington", "frostpoint-field", "giants-bed", "old-cemetery",
                "snowslide-slope", "tunnel-to-the-top", "path-to-the-peak", "crown-shrine", "giants-foot",
                "roaring-sea-caves", "frigid-sea", "three-point-pass", "ballimere-lake", "lakeside-cave",
                "dyna-tree-hill"]
# Small spots inside a zone, drawn as a tag on it when lit (like Hammerlocke's Energy Plant), so the crowded DLC
# blocks stay readable on a phone.
GALAR_INSIDE = {"energy-plant": "hammerlocke", "battle-tower": "wyndon", "master-dojo": "fields-of-honor",
                "iron-ruins": "giants-bed", "rock-peak-ruins": "giants-bed", "iceberg-ruins": "snowslide-slope",
                "split-decision-ruins": "three-point-pass"}


@pytest.fixture(scope="module")
def galar(source):
    return source["galar"]


@pytest.fixture(scope="module")
def galar_names(galar, catch):
    return names_in(catch, galar["games"])


def galar_links(galar):
    return {frozenset(l[:2]) for l in galar["links"]}


def test_galar_table_has_no_errors(galar):
    assert bp.check("galar", galar) == []


def test_galar_covers_sword_shield_only(doc):
    assert doc["regions"]["galar"]["games"] == ["sword-shield"]


def test_galar_routes_1_to_10_exist_with_spots(galar):
    for n in range(1, 11):
        p = galar["places"][f"route-{n}"]
        assert p["n"] == f"Route {n}" and p["k"] == "route"
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Galar_Route_{n}"
        assert "at" in p


def test_the_galar_towns_are_towns(galar):
    towns = {i for i, p in galar["places"].items() if p["k"] == "town"}
    assert towns == GALAR_TOWNS
    assert galar["places"]["stow-on-side"]["n"] == "Stow-on-Side"
    for i in GALAR_TOWNS:
        assert "at" in galar["places"][i], i


@pytest.mark.parametrize("i", WILD_AREA + ISLE_OF_ARMOR + CROWN_TUNDRA)
def test_every_open_area_zone_is_its_own_spot(galar, i):
    assert "at" in galar["places"][i]


def test_galar_seas_are_seas(galar):
    seas = {i for i, p in galar["places"].items() if p["k"] == "sea"}
    assert seas == {"workout-sea", "stepping-stone-sea", "insular-sea", "honeycalm-sea", "frigid-sea"}


@pytest.mark.parametrize("name, place", [
    ("Max Raid Battles: Dusty Bowl", "dusty-bowl"), ("Max Raid Battles: Rolling Fields", "rolling-fields"),
    ("Max Raid Battles: Axew's Eye", "axews-eye"), ("Max Raid Battles: Motostoke Riverbank", "motostoke-riverbank"),
    ("Max Raid Battles: Fields of Honor", "fields-of-honor"), ("Max Raid Battles: Honeycalm Island", "honeycalm-island"),
    ("Max Raid Battles: Honeycalm Sea", "honeycalm-sea"), ("Max Raid Battles: Giant's Bed", "giants-bed"),
    ("Gigantamax Raid Battles: Lake of Outrage", "lake-of-outrage"),
    ("Gigantamax Raid Battles: Stepping-Stone Sea", "stepping-stone-sea"),
    ("Gigantamax Raid Battles: Dyna Tree Hill", "dyna-tree-hill"),
    ("Gigantamax Raid Battles: Courageous Cavern", "courageous-cavern"),
    # Serebii's combined names: the zone after "Max Raid Battles:" wins
    ("Ballimere Lake Max Raid Battles: Frostpoint Field", "frostpoint-field"),
    ("Giant's Foot Max Raid Battles: Frostpoint Field", "frostpoint-field"),
    ("Three-Point Pass Max Raid Battles: Slippery Slope", "slippery-slope"),
    ("Max Raid Battles: Honeycalm Sea Frigid Sea", "honeycalm-sea")])
def test_raid_rows_map_to_their_zone(galar, name, place):
    assert galar["alias"][name] == place


def test_dynamax_adventures_are_in_the_max_lair(galar):
    for n in ("Dynamax Adventures", "Dynamax Adventures Max Raid Battles: Giant's Bed", "Max Lair"):
        assert galar["alias"][n] == "max-lair", n
    assert galar["places"]["max-lair"]["k"] == "cave"


def test_roaming_and_placeless_rows_are_skipped(galar, galar_names):
    for n in ("Wild Area (Roaming)", "The Isle of Armor (Roaming)", "The Crown Tundra (Roaming)", "Max Raid Battles",
              "Use Max Soup", "Strong Spawn in Wild Area", "Gift for linking Pokémon Go"):
        assert n in galar_names and n not in galar["alias"] and bp.skipped(n, galar["skip"]), n


def test_every_galar_alias_is_a_real_catch_name(galar, galar_names):
    assert sorted(set(galar["alias"]) - galar_names) == []


def test_every_galar_skip_entry_is_still_in_catch_json(galar, galar_names):
    stale = [s for s in galar["skip"] if not any(bp.skipped(n, {s: ""}) for n in galar_names)]
    assert stale == []


def test_every_sword_shield_name_is_aliased_or_skipped(galar, galar_names):
    assert len(galar_names) == 190
    assert sorted(n for n in galar_names if n not in galar["alias"] and not bp.skipped(n, galar["skip"])) == []


@pytest.mark.parametrize("name, place", [
    ("Route 1", "route-1"), ("Route 10", "route-10"), ("Turffield", "turffield"), ("Hulbury", "hulbury"),
    ("Motostoke", "motostoke"), ("Motostoke Outskirts", "motostoke-outskirts"), ("Freezington", "freezington"),
    ("Slumbering Weald", "slumbering-weald"), ("Galar Mine", "galar-mine"), ("Galar Mine No. 2", "galar-mine-no-2"),
    ("Glimwood Tangle", "glimwood-tangle"), ("Energy Plant", "energy-plant"), ("Rolling Fields", "rolling-fields"),
    ("Giant's Seat", "giants-seat"), ("Brawlers' Cave", "brawlers-cave"), ("Warm-Up Tunnel", "warm-up-tunnel"),
    ("Roaring-Sea Caves", "roaring-sea-caves"), ("Iron Ruins", "iron-ruins"), ("Iceberg Ruins", "iceberg-ruins"),
    ("Rock Peak Ruins", "rock-peak-ruins"), ("Split-Decision Ruins", "split-decision-ruins"),
    ("Trade in Ballonlea", "ballonlea"), ("Trade in Circhester", "circhester"), ("Trade in Spikemuth", "spikemuth"),
    ("Trade in Turffield", "turffield"), ("Gift from Leon in Postwick", "postwick"),
    ("Gift from Leon in Postwick (Charmander)", "postwick"), ("Wedgehurst after speaking with Avery", "wedgehurst"),
    ("Wedgehurst after speaking with Klara", "wedgehurst"), ("Gift in Battle Tower", "battle-tower"),
    ("Gift in Master Dojo", "master-dojo"), ("Gift from Mustard in Master Dojo", "master-dojo"),
    ("Gift from Hyde in Master Dojo", "master-dojo"),
    ("Gift from Diglett Master (Find 5 Diglett)", "fields-of-honor"),
    ("Gift from Diglett Master if Sobble is your starter (Find 100 Diglett)", "fields-of-honor"),
    ("Revive Fossilized Bird & Fossilized Dino in Route 6", "route-6"),
    ("Meetup Spot (Gift if you have Let's Go, Pikachu! save data)", "meetup-spot")])
def test_known_galar_names_map_to_the_right_place(galar, name, place):
    assert galar["alias"][name] == place


def test_galar_buildings_and_ruins_sit_in_their_places(galar):
    inside = {i: p["in"] for i, p in galar["places"].items() if "in" in p}
    assert inside == GALAR_INSIDE


def test_galar_places_without_catches_are_left_off(galar):
    for i in ("route-9-tunnel", "tower-of-waters", "tower-of-darkness", "armor-station", "crown-tundra-station",
              "wild-area-station", "rose-tower"):
        assert i not in galar["places"], i


@pytest.mark.parametrize("chain", [
    # the main road
    ["slumbering-weald", "postwick", "route-1", "wedgehurst", "route-2"],
    ["motostoke", "route-3", "galar-mine", "route-4", "turffield", "route-5", "hulbury", "galar-mine-no-2",
     "motostoke-outskirts", "motostoke"],
    ["hammerlocke", "route-6", "stow-on-side", "glimwood-tangle", "ballonlea"],
    ["hammerlocke", "route-7", "route-8", "circhester", "route-9", "spikemuth"],
    ["route-7", "route-9"], ["route-10", "wyndon"],
    # the Wild Area, Motostoke up to Hammerlocke
    ["meetup-spot", "rolling-fields", "west-lake-axewell", "east-lake-axewell", "south-lake-miloch",
     "north-lake-miloch", "motostoke-riverbank", "bridge-field", "stony-wilderness", "giants-mirror",
     "hammerlocke-hills", "hammerlocke"],
    ["motostoke", "west-lake-axewell", "rolling-fields", "dappled-grove", "watchtower-ruins"],
    ["motostoke", "east-lake-axewell", "axews-eye"], ["south-lake-miloch", "giants-seat", "north-lake-miloch"],
    ["stony-wilderness", "dusty-bowl", "giants-cap", "lake-of-outrage", "hammerlocke-hills"],
    # the Isle of Armor
    ["fields-of-honor", "soothing-wetlands", "forest-of-focus", "training-lowlands", "warm-up-tunnel",
     "potbottom-desert"],
    ["soothing-wetlands", "brawlers-cave", "challenge-road"], ["training-lowlands", "honeycalm-sea", "honeycalm-island"],
    ["fields-of-honor", "courageous-cavern", "loop-lagoon", "stepping-stone-sea", "insular-sea"],
    ["fields-of-honor", "workout-sea", "stepping-stone-sea"], ["soothing-wetlands", "challenge-beach", "honeycalm-sea"],
    # the Crown Tundra
    ["max-lair", "slippery-slope", "freezington", "frostpoint-field", "giants-bed", "snowslide-slope",
     "tunnel-to-the-top", "path-to-the-peak", "crown-shrine"],
    ["giants-bed", "giants-foot", "roaring-sea-caves", "frigid-sea", "three-point-pass"],
    ["dyna-tree-hill", "ballimere-lake", "lakeside-cave"], ["giants-bed", "ballimere-lake"],
    ["giants-bed", "old-cemetery"]])
def test_galar_roads(galar, chain):
    links = galar_links(galar)
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_galar_blocks_are_joined_by_train_not_by_lines(galar):
    ferried = {frozenset(pair) for pair in galar["ferry"]}
    assert {frozenset(("wedgehurst", "fields-of-honor")), frozenset(("wedgehurst", "slippery-slope")),
            frozenset(("wedgehurst", "meetup-spot")), frozenset(("hammerlocke", "route-10"))} == ferried
    block = {i: "A" for i in ISLE_OF_ARMOR + ["master-dojo"]}
    block.update({i: "C" for i in CROWN_TUNDRA + ["iron-ruins", "rock-peak-ruins", "iceberg-ruins",
                                                   "split-decision-ruins"]})
    for a, b, _ in galar["links"]:
        assert block.get(a, "G") == block.get(b, "G"), (a, b)
    assert set(ISLE_OF_ARMOR) | set(CROWN_TUNDRA) <= set(galar["places"])


def test_galar_blocks_keep_apart_on_the_grid(galar):
    def box(ids):
        xs = [galar["places"][i]["at"][0] for i in ids]
        ys = [galar["places"][i]["at"][1] for i in ids]
        return min(xs), min(ys), max(xs), max(ys)
    main = [i for i, p in galar["places"].items() if "at" in p and i not in ISLE_OF_ARMOR + CROWN_TUNDRA]
    boxes = [box(main), box(ISLE_OF_ARMOR), box(CROWN_TUNDRA)]
    for m in range(3):
        for n in range(m + 1, 3):
            a, b = boxes[m], boxes[n]
            assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1], (m, n)


def test_galar_block_names_are_drawn_as_labels(galar, doc):
    assert [l["n"] for l in galar["labels"]] == ["Wild Area", "Isle of Armor", "Crown Tundra"]
    assert doc["regions"]["galar"]["labels"] == galar["labels"]


# MARK: Paldea (Scarlet/Violet on one map; main Paldea, Kitakami and the Terarium as three blocks joined by no line)

PALDEA_TOWNS = {"cabo-poco", "los-platos", "mesagoza", "cortondo", "artazon", "levincia", "zapapico", "cascarrafa",
                "porto-marinada", "medali", "montenevera", "alfornada", "pokemon-league", "mossui-town"}
NUMBERS = ["One", "Two", "Three", "Four", "Five", "Six"]
PROVINCE_AREAS = ([("South", n) for n in NUMBERS] + [(d, n) for d in ("East", "West", "North") for n in NUMBERS[:3]])
PALDEA_ZONES = ["asado-desert", "tagtree-thicket", "casseroya-lake", "glaseado-mountain", "dalizapa-passage",
                "alfornada-cavern", "socarrat-trail", "poco-path", "inlet-grotto", "great-crater-of-paldea"]
PALDEAN_SEAS = ["north-paldean-sea", "south-paldean-sea", "east-paldean-sea", "west-paldean-sea"]
KITAKAMI = ["mossui-town", "kitakami-road", "apple-hills", "revelers-road", "kitakami-hall",
            "mossfell-confluence", "fellhorn-gorge", "kitakami-wilds", "paradise-barrens", "wistful-fields",
            "oni-mountain", "crystal-pool", "chilling-waterhead"]
TERARIUM = ["central-plaza", "savanna-biome", "coastal-biome", "canyon-biome", "polar-biome"]
# Small spots inside a bigger one, drawn as a tag on it when lit, so the crowded blocks stay readable on a phone.
PALDEA_INSIDE = {"area-zero": "great-crater-of-paldea", "timeless-woods": "kitakami-wilds",
                 "dreaded-den": "oni-mountain", "onis-maw": "oni-mountain", "infernal-pass": "oni-mountain",
                 "torchlit-labyrinth": "coastal-biome", "loyalty-plaza": "mossui-town",
                 "blueberry-academy": "central-plaza", "chargestone-cavern": "polar-biome"}


def area_id(d, n):
    return f"{d.lower()}-province-area-{n.lower()}"


@pytest.fixture(scope="module")
def paldea(source):
    return source["paldea"]


@pytest.fixture(scope="module")
def paldea_names(paldea, catch):
    return names_in(catch, paldea["games"])


def paldea_links(paldea):
    return {frozenset(l[:2]) for l in paldea["links"]}


def test_paldea_table_has_no_errors(paldea):
    assert bp.check("paldea", paldea) == []


def test_paldea_covers_scarlet_violet_only(doc):
    assert doc["regions"]["paldea"]["games"] == ["scarlet-violet"]


@pytest.mark.parametrize("d, n", PROVINCE_AREAS)
def test_every_province_area_is_its_own_spot(paldea, d, n):
    p = paldea["places"][area_id(d, n)]
    assert p["n"] == f"{d} Area {NUMBERS.index(n) + 1}" and p["k"] == "area"  # short, so the map stays readable
    assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/{d}_Province_(Area_{n})"
    assert "at" in p


def test_the_paldea_towns_are_towns(paldea):
    towns = {i for i, p in paldea["places"].items() if p["k"] == "town"}
    assert towns == PALDEA_TOWNS
    assert paldea["places"]["pokemon-league"]["n"] == "Pokémon League"
    for i in PALDEA_TOWNS:
        assert "at" in paldea["places"][i], i


@pytest.mark.parametrize("i", PALDEA_ZONES + PALDEAN_SEAS + KITAKAMI + TERARIUM)
def test_every_paldea_zone_is_its_own_spot(paldea, i):
    assert "at" in paldea["places"][i]


def test_paldea_seas_are_seas(paldea):
    seas = {i for i, p in paldea["places"].items() if p["k"] == "sea"}
    assert seas == set(PALDEAN_SEAS)


def test_paldea_tags_sit_in_their_places(paldea):
    inside = {i: p["in"] for i, p in paldea["places"].items() if "in" in p}
    assert inside == PALDEA_INSIDE


def paldea_main(paldea):
    return [i for i, p in paldea["places"].items() if "at" in p and i not in KITAKAMI + TERARIUM]


def test_each_paldean_sea_is_on_its_own_side_of_paldea(paldea):
    at = {i: p["at"] for i, p in paldea["places"].items() if "at" in p}
    for n in NUMBERS[:3]:
        assert at["north-paldean-sea"][1] < at[area_id("North", n)][1], n
        assert at["east-paldean-sea"][0] > at[area_id("East", n)][0], n
        assert at["west-paldean-sea"][0] < at[area_id("West", n)][0], n
    for n in NUMBERS:
        assert at["south-paldean-sea"][1] > at[area_id("South", n)][1], n


def test_the_great_crater_is_in_the_middle(paldea):
    at = {i: p["at"] for i, p in paldea["places"].items() if "at" in p}
    x, y = at["great-crater-of-paldea"]
    for n in NUMBERS[:3]:
        assert at[area_id("West", n)][0] < x < at[area_id("East", n)][0], n
        assert at[area_id("North", n)][1] < y, n
    for n in NUMBERS:
        assert at[area_id("South", n)][1] > y, n


@pytest.mark.parametrize("name", ["All over Paldea"] + [f"Tera Raid Battles: {n} Star Raid Battles" for n in range(1, 7)])
def test_raid_and_everywhere_rows_are_skipped(paldea, paldea_names, name):
    assert name in paldea_names and name not in paldea["alias"] and bp.skipped(name, paldea["skip"])


def test_every_paldea_alias_is_a_real_catch_name(paldea, paldea_names):
    assert sorted(set(paldea["alias"]) - paldea_names) == []


def test_every_paldea_skip_entry_is_still_in_catch_json(paldea, paldea_names):
    stale = [s for s in paldea["skip"] if not any(bp.skipped(n, {s: ""}) for n in paldea_names)]
    assert stale == []


def test_every_scarlet_violet_name_is_aliased_or_skipped(paldea, paldea_names):
    assert len(paldea_names) == 116
    assert sorted(n for n in paldea_names if n not in paldea["alias"] and not bp.skipped(n, paldea["skip"])) == []


@pytest.mark.parametrize("name, place", [
    ("South Province Area One", "south-province-area-one"), ("North Province Area Three", "north-province-area-three"),
    ("Cortondo", "cortondo"), ("Asado Desert", "asado-desert"), ("Great Crater of Paldea", "great-crater-of-paldea"),
    ("Area Zero", "area-zero"), ("Pokemon League", "pokemon-league"), ("North Paldean Sea", "north-paldean-sea"),
    ("Inlet Grotto", "inlet-grotto"), ("Socarrat Trail", "socarrat-trail"),
    # season, time-of-day and style forms light the place after the colon
    ("Spring Form: South Province Area Five", "south-province-area-five"),
    ("Autumn Form: Socarrat Trail", "socarrat-trail"), ("Winter Form: Glaseado Mountain", "glaseado-mountain"),
    ("Midnight Form: Alfornada Cavern", "alfornada-cavern"), ("Dusk Form: North Province Area One", "north-province-area-one"),
    ("Baile Style: East Province Area One", "east-province-area-one"),
    ("Pom-Pom Style: South Province Area One", "south-province-area-one"),
    # Shellos/Gastrodon's East Sea and West Sea forms, not the seas
    ("East Sea: North Province Area Three", "north-province-area-three"), ("West Sea: Cortondo", "cortondo"),
    ("West Sea: Casseroya Lake", "casseroya-lake"),
    # Snacksworth's legendaries, typo and all
    ("Alfornado Cavern - Requires Snack from Snacksworth", "alfornada-cavern"),
    ("Pokémon League - Requires Snack from Snacksworth", "pokemon-league"),
    ("Poco Path - Requires Snack from Snacksworth", "poco-path"),
    ("North Paldean Sea - Requires Snack from Snacksworth", "north-paldean-sea"),
    # gifts and trades
    ("Starter Pokémon in Cabo Poco", "cabo-poco"), ("Trade in Cascarrafa", "cascarrafa"),
    ("Gift from Salvatore", "mesagoza"), ("League Club Trade with Salvatore", "blueberry-academy"),
    ("Mossfell Confluence (Gift)", "mossfell-confluence"), ("Reveler's Road (Egg Gift)", "revelers-road"),
    ("Timeless Woods (Bloodmoon)", "timeless-woods"), ("Timeless Woods (White-Striped Form)", "timeless-woods"),
    # Kitakami and the Terarium
    ("Oni's Maw", "onis-maw"), ("Dreaded Den", "dreaded-den"), ("Kitakami Wilds", "kitakami-wilds"),
    ("Chargestone Cavern", "chargestone-cavern"), ("Torchlit Labyrinth", "torchlit-labyrinth"),
    ("Coastal Biome - Spin in middle of cyclone and turn camera on to Sepia Filter", "coastal-biome"),
    ("Coastal BiomePolar Biome", "coastal-biome")])  # two names run together in the source; the first wins
def test_known_paldea_names_map_to_the_right_place(paldea, name, place):
    assert paldea["alias"][name] == place


@pytest.mark.parametrize("chain", [
    # the south: Cabo Poco up to Mesagoza, and round it
    ["cabo-poco", "poco-path", "south-province-area-one", "mesagoza"], ["poco-path", "inlet-grotto"],
    ["south-province-area-one", "los-platos"],
    ["south-province-area-four", "south-province-area-one", "south-province-area-five", "south-province-area-three",
     "mesagoza", "south-province-area-two", "south-province-area-four", "south-province-area-six",
     "west-province-area-one"],
    ["south-province-area-two", "cortondo"], ["south-province-area-six", "alfornada"],
    ["south-province-area-six", "alfornada-cavern"], ["mesagoza", "pokemon-league"],
    # the east
    ["south-province-area-three", "artazon", "east-province-area-one", "east-province-area-two", "levincia"],
    ["east-province-area-one", "south-province-area-three"],
    ["east-province-area-two", "east-province-area-three", "zapapico", "dalizapa-passage"],
    ["east-province-area-three", "tagtree-thicket", "glaseado-mountain"],
    # the north
    ["east-province-area-three", "north-province-area-two", "north-province-area-one", "glaseado-mountain",
     "montenevera"],
    ["tagtree-thicket", "north-province-area-one"], ["glaseado-mountain", "north-province-area-three"],
    ["glaseado-mountain", "dalizapa-passage", "medali"],
    # the west
    ["west-province-area-one", "asado-desert", "cascarrafa", "west-province-area-one"],
    ["asado-desert", "west-province-area-two", "porto-marinada"],
    ["west-province-area-two", "west-province-area-three", "medali"],
    ["west-province-area-three", "casseroya-lake", "socarrat-trail"], ["casseroya-lake", "west-province-area-two"],
    ["west-province-area-three", "dalizapa-passage"], ["west-province-area-three", "great-crater-of-paldea"],
    # Kitakami
    ["kitakami-road", "mossui-town", "apple-hills", "wistful-fields", "paradise-barrens", "kitakami-wilds",
     "fellhorn-gorge", "kitakami-hall", "revelers-road", "mossui-town"],
    ["kitakami-road", "mossfell-confluence", "fellhorn-gorge"], ["oni-mountain", "crystal-pool"], ["oni-mountain", "chilling-waterhead"],
    ["kitakami-hall", "oni-mountain"],
    # the Terarium
    ["central-plaza", "savanna-biome"], ["central-plaza", "coastal-biome"],
    ["central-plaza", "canyon-biome"], ["central-plaza", "polar-biome"]])
def test_paldea_roads(paldea, chain):
    links = paldea_links(paldea)
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


@pytest.mark.parametrize("area, sea", [
    ("north-province-area-one", "north-paldean-sea"), ("north-province-area-three", "north-paldean-sea"),
    ("levincia", "east-paldean-sea"), ("porto-marinada", "west-paldean-sea"),
    ("south-province-area-four", "south-paldean-sea")])
def test_paldean_seas_touch_the_areas_on_their_shore(paldea, area, sea):
    assert frozenset((area, sea)) in paldea_links(paldea)


def test_paldea_blocks_are_joined_without_lines(paldea):
    ferried = {frozenset(pair) for pair in paldea["ferry"]}
    assert ferried == {frozenset(("mesagoza", "kitakami-road")), frozenset(("mesagoza", "central-plaza"))}
    block = {i: "K" for i in KITAKAMI + ["timeless-woods", "dreaded-den", "onis-maw", "infernal-pass", "loyalty-plaza"]}
    block.update({i: "T" for i in TERARIUM + ["torchlit-labyrinth", "blueberry-academy", "chargestone-cavern"]})
    for a, b, _ in paldea["links"]:
        assert block.get(a, "P") == block.get(b, "P"), (a, b)


def test_paldea_blocks_keep_apart_on_the_grid(paldea):
    def box(ids):
        xs = [paldea["places"][i]["at"][0] for i in ids]
        ys = [paldea["places"][i]["at"][1] for i in ids]
        return min(xs), min(ys), max(xs), max(ys)
    boxes = [box(paldea_main(paldea)), box(KITAKAMI), box(TERARIUM)]
    for m in range(3):
        for n in range(m + 1, 3):
            a, b = boxes[m], boxes[n]
            assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1], (m, n)


def test_paldea_block_names_are_drawn_as_labels(paldea, doc):
    assert [l["n"] for l in paldea["labels"]] == ["Kitakami", "Terarium"]
    assert doc["regions"]["paldea"]["labels"] == paldea["labels"]


# The three parts stand apart on a phone: a band of empty rows under the mainland, and Kitakami's labels clear of
# the Terarium's. Label widths are the app's, in grid columns at the phone map width (351 pt over 60 columns).
PALDEA_GAP_ROWS = 6
PALDEA_GAP_COLUMNS = 2
CELL = 351.2 / 60


def label_half_width(p):
    """Half a place's drawn label, in grid columns (towns drop " Town" or " District" and are upper-case and bolder)."""
    n = p["n"]
    if p["k"] in ("route", "sea"):
        return (len(n) * 5.6 + 7) / 2 / CELL
    if p["k"] == "town":
        return (len(n.removesuffix(" Town").removesuffix(" District")) * 5.5 + 17) / 2 / CELL
    return (len(n) * 3.9 + 8) / 2 / CELL


def test_kitakami_and_the_terarium_sit_well_below_the_mainland(paldea):
    lowest = max(paldea["places"][i]["at"][1] for i in paldea_main(paldea))
    below = [paldea["places"][i]["at"][1] for i in KITAKAMI + TERARIUM] + [l["at"][1] for l in paldea["labels"]]
    assert min(below) - lowest >= PALDEA_GAP_ROWS


def test_kitakami_and_the_terarium_dont_share_columns(paldea):
    def edges(ids):
        ps = [paldea["places"][i] for i in ids]
        return (min(p["at"][0] + .5 - label_half_width(p) for p in ps),
                max(p["at"][0] + .5 + label_half_width(p) for p in ps))
    kitakami, terarium = edges(KITAKAMI), edges(TERARIUM)
    assert kitakami[1] + PALDEA_GAP_COLUMNS <= terarium[0]


def test_each_block_caption_sits_over_its_own_block(paldea):
    labels = {l["n"]: l["at"] for l in paldea["labels"]}
    tx = [paldea["places"][i]["at"][0] for i in TERARIUM]
    kx = [paldea["places"][i]["at"][0] for i in KITAKAMI]
    assert min(tx) <= labels["Terarium"][0] <= max(tx)
    assert min(kx) <= labels["Kitakami"][0] <= max(kx)


# MARK: Hisui (Legends: Arceus on one map; five captioned area blocks round Jubilife Village, joined by no line)

HISUI_AREAS = {
    "Obsidian Fieldlands": ["aspiration-hill", "floaro-gardens", "horseshoe-plains", "grueling-grove", "worn-bridge",
                            "deertrack-path", "deertrack-heights", "windswept-run", "natures-pantry", "tidewater-dam",
                            "heartwood", "obsidian-falls", "oreburrow-tunnel", "lake-verity", "sandgem-flats",
                            "ramanas-island"],
    "Crimson Mirelands": ["golden-lowlands", "gapejaw-bog", "scarlet-bog", "bolderoll-slope", "sludge-mound",
                          "ursas-ring", "holm-of-trials", "droning-meadow", "cottonsedge-prairie", "lake-valor",
                          "diamond-heath", "cloudpool-ridge", "shrouded-ruins"],
    "Cobalt Coastlands": ["crossing-slope", "ginkgo-landing", "windbreak-stand", "spring-path", "islespy-shore",
                          "veilstone-cape", "seagrass-haven", "firespit-island", "lunkers-lair", "castaway-shore",
                          "tranquility-cove", "aipom-hill", "bathers-lagoon", "hideaway-bay", "deadwood-haunt",
                          "sands-reach", "tombolo-walk"],
    "Coronet Highlands": ["heavenward-lookout", "wayward-wood", "wayward-cave", "fabled-spring", "ancient-quarry",
                          "sonorous-path", "lonely-spring", "clamberclaw-cliffs", "celestica-trail", "primeval-grotto",
                          "bolderoll-ravine", "stonetooth-rows", "celestica-ruins", "sacred-plaza", "cloudcap-pass"],
    "Alabaster Icelands": ["whiteout-valley", "bonechill-wastes", "icebound-falls", "avalanche-slopes", "arenas-approach",
                           "avaluggs-legacy", "snowfall-hot-spring", "glacier-terrace", "lake-acuity", "hearts-crag",
                           "snowpoint-temple"]}
# Each area's starting camp sits by (or in) this spot; the trip from Jubilife's gate goes there, with no line drawn.
HISUI_CAMPS = {"Obsidian Fieldlands": "aspiration-hill", "Crimson Mirelands": "golden-lowlands",
               "Cobalt Coastlands": "crossing-slope", "Coronet Highlands": "heavenward-lookout",
               "Alabaster Icelands": "whiteout-valley"}
# Dark tags: each area's space-time distortion on a central spot, story-only spots and the arena on their parent spot.
HISUI_DISTORTIONS = {"Obsidian Fieldlands": ("fieldlands-distortion", "deertrack-heights"),
                     "Crimson Mirelands": ("mirelands-distortion", "gapejaw-bog"),
                     "Cobalt Coastlands": ("coastlands-distortion", "tranquility-cove"),
                     "Coronet Highlands": ("highlands-distortion", "celestica-trail"),
                     "Alabaster Icelands": ("icelands-distortion", "avaluggs-legacy")}
HISUI_INSIDE = {"grandtree-arena": "heartwood", "turnback-cave": "spring-path", "seaside-hollow": "veilstone-cape",
                "lava-dome-sanctum": "firespit-island", "temple-of-sinnoh": "cloudcap-pass", "moonpeak": "sacred-plaza",
                "icepeak-cavern": "bonechill-wastes"}
HISUI_INSIDE.update({tag: spot for tag, spot in HISUI_DISTORTIONS.values()})


@pytest.fixture(scope="module")
def hisui(source):
    return source["hisui"]


@pytest.fixture(scope="module")
def hisui_names(hisui, catch):
    return names_in(catch, hisui["games"])


def hisui_area_of(i):
    return next((a for a, ids in HISUI_AREAS.items() if i in ids), None)


def test_hisui_table_has_no_errors(hisui):
    assert bp.check("hisui", hisui) == []


def test_hisui_covers_legends_arceus_only(doc):
    assert doc["regions"]["hisui"]["games"] == ["legends-arceus"]
    assert doc["regions"]["hisui"]["name"] == "Hisui"


@pytest.mark.parametrize("area", HISUI_AREAS)
def test_every_hisui_sub_spot_is_its_own_spot(hisui, area):
    for i in HISUI_AREAS[area]:
        p = hisui["places"][i]
        assert "at" in p and p["k"] in ("area", "cave", "sea"), i


def test_jubilife_village_is_the_only_town(hisui):
    towns = {i: p for i, p in hisui["places"].items() if p["k"] == "town"}
    assert list(towns) == ["jubilife-village"]
    assert towns["jubilife-village"]["n"] == "Jubilife Village"
    assert towns["jubilife-village"]["url"] == "https://bulbapedia.bulbagarden.net/wiki/Jubilife_Village"


def test_hisui_places_are_the_sub_spots_the_village_and_the_tags(hisui):
    expected = {i for ids in HISUI_AREAS.values() for i in ids} | {"jubilife-village"} | set(HISUI_INSIDE)
    assert set(hisui["places"]) == expected


def test_hisui_tags_sit_on_their_spots(hisui):
    assert {i: p["in"] for i, p in hisui["places"].items() if "in" in p} == HISUI_INSIDE


@pytest.mark.parametrize("area", HISUI_DISTORTIONS)
def test_each_area_has_a_space_time_distortion_tag_lit_by_its_rows(hisui, area):
    tag, spot = HISUI_DISTORTIONS[area]
    assert hisui["places"][tag]["n"] == "Space-time Distortion"
    assert hisui_area_of(spot) == area
    assert hisui["alias"][f"{area}: Space-time Distortion"] == tag


@pytest.mark.parametrize("name, place", [
    ("Obsidian Fieldlands: Heartwood", "heartwood"), ("Obsidian Fieldlands: Grandtree Arena", "grandtree-arena"),
    ("Crimson Mirelands: Gapejaw Bog", "gapejaw-bog"), ("Crimson Mirelands: Ursa's Ring", "ursas-ring"),
    ("Cobalt Coastlands: Bathers' Lagoon", "bathers-lagoon"), ("Cobalt Coastlands: Crossing Slope", "crossing-slope"),
    ("Cobalt Coastlands: Tombolo Walks", "tombolo-walk"),  # the spot is Tombolo Walk
    ("Coronet Highlands: Bolderoll Ravine", "bolderoll-ravine"), ("Crimson Mirelands: Bolderoll Slope", "bolderoll-slope"),
    ("Alabaster Icelands: Avalugg's Legacy", "avaluggs-legacy"), ("Alabaster Icelands: Icepeak Cavern", "icepeak-cavern"),
    # story and gender suffixes light the real spot
    ("Crimson Mirelands: Lake Valor (Story)", "lake-valor"), ("Obsidian Fieldlands: Lake Verity (Story)", "lake-verity"),
    ("Alabaster Icelands: Lake Acuity (Story)", "lake-acuity"), ("Alabaster Icelands: Bonechill Wastes (Story)", "bonechill-wastes"),
    ("Cobalt Coastlands: Islespy Shore (Male Only)", "islespy-shore"),
    ("Cobalt Coastlands: Tranquility Cove (Female Only)", "tranquility-cove"),
    # story-only spots are tags on their parent spot
    ("Coronet Highlands: Temple of Sinnoh (Story)", "temple-of-sinnoh"), ("Coronet Highlands: Moonpeak (Story)", "moonpeak"),
    ("Cobalt Coastlands: Turnback Cave (Story)", "turnback-cave"), ("Cobalt Coastlands: Lava Dome Sanctum (Story)", "lava-dome-sanctum"),
    ("Cobalt Coastlands: Seaside Hollow (Story)", "seaside-hollow"),
    # typos in the source
    ("Cobalt Coastlands: Aipom Hil", "aipom-hill"), ("Obsidian Fieldlands: Tidewater Damn", "tidewater-dam"),
    ("Obsidian Fieldlands: Grueling Cove", "grueling-grove"),  # no Grueling Cove exists; Combee lives in the Grove
    ("Gift from Laventon", "jubilife-village")])
def test_known_hisui_names_map_to_the_right_place(hisui, name, place):
    assert hisui["alias"][name] == place


@pytest.mark.parametrize("name", ["Everywhere", "Gift from Side Quest", "Obsidian Fieldlands: Crossing Slope"])
def test_hisui_rows_with_no_one_spot_are_skipped(hisui, hisui_names, name):
    assert name in hisui_names and name not in hisui["alias"] and bp.skipped(name, hisui["skip"])


def test_every_hisui_alias_is_a_real_catch_name(hisui, hisui_names):
    assert sorted(set(hisui["alias"]) - hisui_names) == []


def test_every_hisui_skip_entry_is_still_in_catch_json(hisui, hisui_names):
    assert [s for s in hisui["skip"] if not any(bp.skipped(n, {s: ""}) for n in hisui_names)] == []


def test_every_legends_arceus_name_is_aliased_or_skipped(hisui, hisui_names):
    assert len(hisui_names) == 103
    assert sorted(n for n in hisui_names if n not in hisui["alias"] and not bp.skipped(n, hisui["skip"])) == []


def test_every_area_row_lights_a_spot_in_that_area(hisui):
    for name, i in hisui["alias"].items():
        if ": " in name:
            area = name.split(": ")[0]
            spot = hisui["places"][i].get("in", i)
            assert hisui_area_of(spot) == area, name


@pytest.mark.parametrize("chain", [
    # the Fieldlands
    ["floaro-gardens", "aspiration-hill", "horseshoe-plains", "worn-bridge", "deertrack-heights", "natures-pantry",
     "tidewater-dam", "heartwood", "oreburrow-tunnel", "obsidian-falls", "grueling-grove", "horseshoe-plains"],
    ["grueling-grove", "worn-bridge"], ["aspiration-hill", "deertrack-path", "windswept-run", "natures-pantry"],
    ["deertrack-path", "deertrack-heights", "windswept-run"],
    ["aspiration-hill", "sandgem-flats", "lake-verity"], ["sandgem-flats", "ramanas-island"],
    # the Mirelands
    ["golden-lowlands", "gapejaw-bog", "scarlet-bog", "bolderoll-slope", "diamond-heath", "golden-lowlands"],
    ["diamond-heath", "cloudpool-ridge", "shrouded-ruins"],
    ["shrouded-ruins", "lake-valor", "cottonsedge-prairie", "droning-meadow"],
    ["gapejaw-bog", "sludge-mound", "ursas-ring"], ["sludge-mound", "holm-of-trials"],
    # the Coastlands
    ["crossing-slope", "windbreak-stand", "spring-path", "islespy-shore"], ["windbreak-stand", "veilstone-cape"],
    ["crossing-slope", "ginkgo-landing", "aipom-hill", "bathers-lagoon", "deadwood-haunt", "sands-reach", "tombolo-walk"],
    ["bathers-lagoon", "hideaway-bay"], ["veilstone-cape", "seagrass-haven", "firespit-island", "lunkers-lair",
                                         "veilstone-cape", "castaway-shore", "tranquility-cove", "ginkgo-landing"],
    # the Highlands
    ["heavenward-lookout", "wayward-cave", "wayward-wood", "ancient-quarry", "sonorous-path", "lonely-spring",
     "heavenward-lookout"],
    ["wayward-wood", "fabled-spring", "bolderoll-ravine", "stonetooth-rows", "sacred-plaza", "cloudcap-pass"],
    ["sonorous-path", "celestica-trail", "bolderoll-ravine"], ["celestica-trail", "primeval-grotto"],
    ["lonely-spring", "clamberclaw-cliffs", "celestica-ruins", "sacred-plaza"],
    # the Icelands
    ["whiteout-valley", "bonechill-wastes", "icebound-falls", "avalanche-slopes", "arenas-approach"],
    ["bonechill-wastes", "avaluggs-legacy", "lake-acuity", "glacier-terrace", "snowfall-hot-spring", "avaluggs-legacy"],
    ["arenas-approach", "snowfall-hot-spring"], ["avaluggs-legacy", "hearts-crag"], ["glacier-terrace", "snowpoint-temple"]])
def test_hisui_paths(hisui, chain):
    links = {frozenset(l[:2]) for l in hisui["links"]}
    for a, b in zip(chain, chain[1:]):
        assert frozenset((a, b)) in links, (a, b)


def test_the_areas_are_reached_from_jubilife_with_no_line(hisui):
    assert {frozenset(f) for f in hisui["ferry"]} == {frozenset(("jubilife-village", c)) for c in HISUI_CAMPS.values()}
    for a, b, r in hisui["links"]:
        assert r is None and hisui_area_of(a) == hisui_area_of(b) is not None, (a, b)


def hisui_box(hisui, area):
    xs = [hisui["places"][i]["at"][0] for i in HISUI_AREAS[area]]
    ys = [hisui["places"][i]["at"][1] for i in HISUI_AREAS[area]]
    return min(xs), min(ys), max(xs), max(ys)


def test_the_five_blocks_keep_apart_on_the_grid(hisui):
    boxes = {a: hisui_box(hisui, a) for a in HISUI_AREAS}
    names = list(boxes)
    for m, a in enumerate(names):
        for b in names[m + 1:]:
            p, q = boxes[a], boxes[b]
            assert p[2] < q[0] or q[2] < p[0] or p[3] < q[1] or q[3] < p[1], (a, b)


def test_the_blocks_sit_by_the_compass(hisui):
    """Bulbapedia: the Fieldlands in the south-west, the Mirelands south-east, the Coastlands on the east side, the
    Highlands in the core (Mount Coronet), the Icelands the most northern part; Jubilife on the western shore, west of
    the Fieldlands and the Coastlands."""
    box = {a: hisui_box(hisui, a) for a in HISUI_AREAS}
    centre = {a: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for a, b in box.items()}
    high, field, mire, coast = (centre[a] for a in ("Coronet Highlands", "Obsidian Fieldlands", "Crimson Mirelands",
                                                     "Cobalt Coastlands"))
    assert box["Alabaster Icelands"][3] < box["Coronet Highlands"][1]  # the Icelands above the Highlands
    assert high[1] < field[1] and high[1] < mire[1]  # the Highlands north of the south
    assert field[0] < mire[0] and field[1] > high[1]  # the Fieldlands south-west
    assert coast[0] > high[0] and coast[0] > field[0]  # the Coastlands east
    x, y = hisui["places"]["jubilife-village"]["at"]
    assert x < field[0] and x < box["Cobalt Coastlands"][0]


def test_hisui_block_names_are_drawn_as_labels_over_their_blocks(hisui, doc):
    assert [l["n"] for l in hisui["labels"]] == list(HISUI_AREAS)
    assert doc["regions"]["hisui"]["labels"] == hisui["labels"]
    for l in hisui["labels"]:
        x0, y0, x1, y1 = hisui_box(hisui, l["n"])
        assert x0 - 4 <= l["at"][0] <= x1 + 4 and y0 - 4 <= l["at"][1] <= y1 + 4, l["n"]


def test_hisui_places_link_to_bulbapedia(hisui):
    for i, p in hisui["places"].items():
        assert p["url"].startswith("https://bulbapedia.bulbagarden.net/wiki/"), i


# The blocks read apart on a phone: Hisui is drawn taller than the other maps (the app lets a tall grid grow past the
# usual height cap), so each block gets its own band or column with empty grid between it and the next. Extents are
# drawn label edges in grid columns (CELL, as for Paldea) and label rows.
HISUI_GAP_ROWS = 6
HISUI_GAP_COLUMNS = 3


def caption_half_width(n):
    """Half a block caption (upper-case, italic, spaced), in grid columns."""
    return (len(n) * 5.2 + 6) / 2 / CELL


def hisui_extents(hisui):
    """Each area (spots and caption) and Jubilife Village as (left, top, right, bottom)."""
    captions = {l["n"]: l["at"] for l in hisui["labels"]}
    out = {}
    for block, ids in list(HISUI_AREAS.items()) + [("Jubilife Village", ["jubilife-village"])]:
        spans = []
        for i in ids:
            p = hisui["places"][i]
            spans.append((p["at"][0] + .5 - label_half_width(p), p["at"][1], p["at"][0] + .5 + label_half_width(p)))
        if block in captions:
            x, y = captions[block]
            spans.append((x + .5 - caption_half_width(block), y, x + .5 + caption_half_width(block)))
        out[block] = (min(s[0] for s in spans), min(s[1] for s in spans), max(s[2] for s in spans),
                      max(s[1] for s in spans))
    return out


def test_the_hisui_grid_is_tall(hisui):
    columns, rows = hisui["grid"]
    assert columns == 60 and rows >= 100
    assert rows * 0.92 / columns > 1.3  # the app's rule for a map that may grow past the usual height
    assert 351 * rows * 0.92 / columns <= 640


def test_each_hisui_block_stands_apart_from_the_others(hisui):
    boxes = hisui_extents(hisui)
    names = list(boxes)
    for m, a in enumerate(names):
        for b in names[m + 1:]:
            p, q = boxes[a], boxes[b]
            assert (p[3] + HISUI_GAP_ROWS <= q[1] or q[3] + HISUI_GAP_ROWS <= p[1]
                    or p[2] + HISUI_GAP_COLUMNS <= q[0] or q[2] + HISUI_GAP_COLUMNS <= p[0]), (a, b)


def test_jubilife_has_room_above_and_below(hisui):
    j = hisui["places"]["jubilife-village"]
    jl, jr = j["at"][0] + .5 - label_half_width(j), j["at"][0] + .5 + label_half_width(j)
    others = [(p["at"][0] + .5 - label_half_width(p), p["at"][1], p["at"][0] + .5 + label_half_width(p))
              for i, p in hisui["places"].items() if "at" in p and i != "jubilife-village"]
    others += [(l["at"][0] + .5 - caption_half_width(l["n"]), l["at"][1], l["at"][0] + .5 + caption_half_width(l["n"]))
               for l in hisui["labels"]]
    for left, row, right in others:
        assert not (left < jr and jl < right and abs(row - j["at"][1]) <= 3), (left, row, right)


@pytest.mark.parametrize("area", HISUI_AREAS)
def test_each_hisui_caption_has_its_rows_to_itself(hisui, area):
    """No spot of any block on the caption's row or the two either side unless a column gap keeps them apart (the
    Highlands caption read as one line with Wayward Wood)."""
    x, y = next(l["at"] for l in hisui["labels"] if l["n"] == area)
    cl, cr = x + .5 - caption_half_width(area), x + .5 + caption_half_width(area)
    for i, p in hisui["places"].items():
        if "at" not in p or abs(p["at"][1] - y) > 2:
            continue
        pl, pr = p["at"][0] + .5 - label_half_width(p), p["at"][0] + .5 + label_half_width(p)
        assert pr + HISUI_GAP_COLUMNS <= cl or cr + HISUI_GAP_COLUMNS <= pl, i


def test_the_icelands_caption_leaves_room_for_a_sprite(hisui):
    """A picked spot's sprite (34 pt frame, 22 pt kept clear, 3 pt round it) fits between the caption and any Icelands
    spot under or over it: Eevee on Avalanche Slopes touched the caption six rows away. Rows are 0.92 of a column."""
    x, y = next(l["at"] for l in hisui["labels"] if l["n"] == "Alabaster Icelands")
    cl, cr = x + .5 - caption_half_width("Alabaster Icelands"), x + .5 + caption_half_width("Alabaster Icelands")
    for i in HISUI_AREAS["Alabaster Icelands"]:
        p = hisui["places"][i]
        pl, pr = p["at"][0] + .5 - label_half_width(p), p["at"][0] + .5 + label_half_width(p)
        if pl < cr and cl < pr:
            assert abs(p["at"][1] - y) * CELL * 0.92 - 6 - 5.5 >= 22 + 3, i


def test_the_hisui_name_keeps_the_bottom_right_corner(hisui):
    """Nothing in the last rows' right-hand columns, so the region name stays bottom-right with no caption beside it.
    Tags in the bottom half hang above their spot, so checking the spots covers them."""
    columns, rows = hisui["grid"]
    drawn = [(p["at"][0] + .5 + label_half_width(p), p["at"][1]) for p in hisui["places"].values() if "at" in p]
    drawn += [(l["at"][0] + .5 + caption_half_width(l["n"]), l["at"][1]) for l in hisui["labels"]]
    for right, row in drawn:
        assert not (row >= rows - 3 and right > columns - 6), (right, row)


# MARK: Lumiose City (Legends: Z-A on one map; five captioned district wedges round Prism Tower)

# Bulbapedia: Centrico Plaza (Prism Tower) in the middle, belonging to no district; the five districts are wedges
# between the avenues, Rouge north, Jaune east, Vert south-east, Bleu south-west, Magenta west. Each district's
# Wild Zones and the sectors catch.json names sit in its wedge; the plaza zones (2, 3, 7, 8, 16) beside their plaza.
LUMIOSE_DISTRICTS = {
    "Rouge District": ["rouge-district", "wild-zone-3", "wild-zone-4", "wild-zone-13", "rouge-sector-1",
                       "rouge-sector-2", "rouge-sector-4", "rouge-sector-7", "rouge-sector-8"],
    "Jaune District": ["jaune-district", "wild-zone-6", "wild-zone-8", "wild-zone-11", "wild-zone-15", "wild-zone-19",
                       "jaune-sector-3", "jaune-sector-6"],
    "Vert District": ["vert-district", "wild-zone-1", "wild-zone-2", "wild-zone-17", "vert-sector-6", "vert-sector-8",
                      "vert-sector-9"],
    "Bleu District": ["bleu-district", "wild-zone-5", "wild-zone-10", "wild-zone-12", "wild-zone-16", "bleu-sector-3",
                      "bleu-sector-5", "bleu-sector-7", "bleu-sector-9"],
    "Magenta District": ["magenta-district", "wild-zone-7", "wild-zone-9", "wild-zone-14", "wild-zone-18",
                         "magenta-sector-8"]}
LUMIOSE_CENTRE = ["prism-tower", "wild-zone-20"]
# Tags: indoor places on their district, Hyperspace Lumiose on Prism Tower (its gates open round the city; the
# biggest, Newmoon Nightmare's, hangs over the tower).
LUMIOSE_INSIDE = {"sewers-main-access": "bleu-district", "sewers-canal-access": "magenta-district",
                  "lysandre-labs": "magenta-district", "quasartico-inc": "magenta-district",
                  "pokemon-research-lab": "vert-district", "hyperspace-lumiose": "prism-tower"}
LUMIOSE_COMPASS = {"Rouge District": (0, -1), "Jaune District": (1, -0.3), "Vert District": (0.6, 0.8),
                   "Bleu District": (-0.6, 0.8), "Magenta District": (-1, -0.3)}


@pytest.fixture(scope="module")
def lumiose(source):
    return source["lumiose"]


@pytest.fixture(scope="module")
def lumiose_names(lumiose, catch):
    return names_in(catch, lumiose["games"])


def lumiose_district_of(i):
    return next((d for d, ids in LUMIOSE_DISTRICTS.items() if i in ids), None)


def test_lumiose_table_has_no_errors(lumiose):
    assert bp.check("lumiose", lumiose) == []


def test_lumiose_covers_legends_za_only(doc):
    assert doc["regions"]["lumiose"]["games"] == ["legends-za"]
    assert doc["regions"]["lumiose"]["name"] == "Lumiose City"
    assert [i for i, r in doc["regions"].items() if "legends-za" in r["games"]] == ["lumiose"]


def test_every_game_with_catches_now_has_a_map(doc, catch):
    mapped = {g for r in doc["regions"].values() for g in r["games"]}
    assert sorted(set(catch["games"]) - mapped) == []


def test_lumiose_places_are_the_districts_the_centre_and_the_tags(lumiose):
    expected = {i for ids in LUMIOSE_DISTRICTS.values() for i in ids} | set(LUMIOSE_CENTRE) | set(LUMIOSE_INSIDE)
    assert set(lumiose["places"]) == expected


def test_the_five_districts_are_towns_and_nothing_else_is(lumiose):
    towns = sorted(i for i, p in lumiose["places"].items() if p["k"] == "town")
    assert towns == sorted(ids[0] for ids in LUMIOSE_DISTRICTS.values())
    for d, ids in LUMIOSE_DISTRICTS.items():
        assert lumiose["places"][ids[0]]["n"] == d


def test_every_wild_zone_is_its_own_spot(lumiose):
    zones = {i for i in lumiose["places"] if i.startswith("wild-zone-")}
    assert zones == {f"wild-zone-{n}" for n in range(1, 21)}
    for i in zones:
        p = lumiose["places"][i]
        assert p["k"] == "area" and "at" in p and p["n"] == f"Wild Zone {i.rsplit('-', 1)[1]}", i
        assert p["url"] == f"https://bulbapedia.bulbagarden.net/wiki/Wild_Zone_{i.rsplit('-', 1)[1]}", i


def test_prism_tower_is_in_the_middle(lumiose):
    columns, rows = lumiose["grid"]
    x, y = lumiose["places"]["prism-tower"]["at"]
    assert abs(x + .5 - columns / 2) <= 2 and abs(y - rows / 2) <= 4


def test_lumiose_tags_sit_on_their_spots(lumiose):
    assert {i: p["in"] for i, p in lumiose["places"].items() if "in" in p} == LUMIOSE_INSIDE


@pytest.mark.parametrize("district", LUMIOSE_DISTRICTS)
def test_each_district_sits_on_its_compass_side_of_prism_tower(lumiose, district):
    cx, cy = lumiose["places"]["prism-tower"]["at"]
    dx, dy = LUMIOSE_COMPASS[district]
    for i in LUMIOSE_DISTRICTS[district]:
        x, y = lumiose["places"][i]["at"]
        assert (x - cx) * dx + (y - cy) * dy > 0, i  # on the district's side of the tower
        others = [d for d in LUMIOSE_COMPASS if d != district]
        mine = ((x - cx) * dx + (y - cy) * dy) / (dx * dx + dy * dy) ** .5
        for o in others:
            ox, oy = LUMIOSE_COMPASS[o]
            assert mine >= ((x - cx) * ox + (y - cy) * oy) / (ox * ox + oy * oy) ** .5, (i, o)  # nearest its own way


@pytest.mark.parametrize("name, place", [
    ("Wild Zone 1", "wild-zone-1"), ("Wild Zone 20", "wild-zone-20"), ("Wild Zone 3 (Story Only)", "wild-zone-3"),
    ("Vert District", "vert-district"), ("Rouge Sector 1", "rouge-sector-1"),
    ("Bleu District (Bleu Sector 7)", "bleu-sector-7"), ("Rouge District (Rouge Sector 1)", "rouge-sector-1"),
    ("Magenta District (Magenta Sector 8)", "magenta-sector-8"),
    ("The Sewers - Main Access", "sewers-main-access"), ("The Sewers - Canal Access", "sewers-canal-access"),
    ("Lysandre Labs", "lysandre-labs"), ("Quasartico Inc.", "quasartico-inc"),
    ("Pokémon Research Lab", "pokemon-research-lab"),
    ("Gift from Terri at Wild Zone 11 (Side Mission 72)", "wild-zone-11"),
    ("Trade Raichu to Griddella at Quasartico Inc. (Side Mission 108)", "quasartico-inc"),
    # every Hyperspace row lights the one tag
    ("Hyperspace Lumiose", "hyperspace-lumiose"), ("Hyperspace Lumiose - Fire (3 Star)", "hyperspace-lumiose"),
    ("Hyperspace Sky Pillar", "hyperspace-lumiose"), ("Hyperspace Newmoon Nightmare", "hyperspace-lumiose")])
def test_known_lumiose_names_map_to_the_right_place(lumiose, name, place):
    assert lumiose["alias"][name] == place


@pytest.mark.parametrize("name", ["Fire (3 Star)", "Special (5 Star)", "Blue Flower", "Old House",
                                  "Revive Old Amber", "Trade Slowpoke to Quille on South Boulevard (Side Mission 39)"])
def test_lumiose_rows_with_no_one_spot_are_skipped(lumiose, lumiose_names, name):
    assert name in lumiose_names and name not in lumiose["alias"] and bp.skipped(name, lumiose["skip"])


def test_every_hyperspace_row_lights_the_hyperspace_tag(lumiose, lumiose_names):
    hyper = [n for n in lumiose_names if n.startswith("Hyperspace ")]
    assert len(hyper) > 50
    assert {lumiose["alias"].get(n) for n in hyper} == {"hyperspace-lumiose"}


def test_every_lumiose_alias_is_a_real_catch_name(lumiose, lumiose_names):
    assert sorted(set(lumiose["alias"]) - lumiose_names) == []


def test_every_lumiose_skip_entry_is_still_in_catch_json(lumiose, lumiose_names):
    assert [s for s in lumiose["skip"] if not any(bp.skipped(n, {s: ""}) for n in lumiose_names)] == []


def test_every_legends_za_name_is_aliased_or_skipped(lumiose, lumiose_names):
    assert len(lumiose_names) == 179
    assert sorted(n for n in lumiose_names if n not in lumiose["alias"] and not bp.skipped(n, lumiose["skip"])) == []


def test_every_district_row_lights_a_spot_in_that_district(lumiose):
    for name, i in lumiose["alias"].items():
        for d in LUMIOSE_DISTRICTS:
            colour = d.split()[0]
            if name.startswith(colour + " "):
                assert lumiose_district_of(lumiose["places"][i].get("in", i)) == d, name


def test_each_district_street_runs_from_prism_tower_to_its_plaza(lumiose):
    links = {frozenset(l[:2]) for l in lumiose["links"]}
    for ids in LUMIOSE_DISTRICTS.values():
        assert frozenset(("prism-tower", ids[0])) in links, ids[0]
    assert frozenset(("prism-tower", "wild-zone-20")) in links


def test_lumiose_lines_stay_in_their_district_but_wild_zone_11_crosses_the_canal(lumiose):
    for a, b, r in lumiose["links"]:
        assert r is None
        if "prism-tower" in (a, b):
            continue
        pair = {lumiose_district_of(a), lumiose_district_of(b)}
        assert len(pair) == 1 or {a, b} == {"wild-zone-11", "vert-sector-6"}, (a, b)


def test_lumiose_district_names_are_drawn_as_captions_beside_their_wedges(lumiose, doc):
    assert [l["n"] for l in lumiose["labels"]] == list(LUMIOSE_DISTRICTS)
    assert doc["regions"]["lumiose"]["labels"] == lumiose["labels"]
    for l in lumiose["labels"]:
        xs = [lumiose["places"][i]["at"][0] for i in LUMIOSE_DISTRICTS[l["n"]]]
        ys = [lumiose["places"][i]["at"][1] for i in LUMIOSE_DISTRICTS[l["n"]]]
        assert min(xs) - 6 <= l["at"][0] <= max(xs) + 6 and min(ys) - 4 <= l["at"][1] <= max(ys) + 4, l["n"]


def test_the_lumiose_grid_keeps_the_usual_height(lumiose):
    columns, rows = lumiose["grid"]
    assert columns == 60
    assert rows * 0.92 / columns <= 1.3
    assert 351 * rows * 0.92 / columns <= 420


def test_no_two_lumiose_labels_run_into_each_other(lumiose):
    """Spot labels and captions: two on rows less than three apart need a column between them."""
    drawn = [(i, p["at"][0] + .5 - label_half_width(p), p["at"][1], p["at"][0] + .5 + label_half_width(p))
             for i, p in lumiose["places"].items() if "at" in p]
    drawn += [(l["n"], l["at"][0] + .5 - caption_half_width(l["n"]), l["at"][1],
               l["at"][0] + .5 + caption_half_width(l["n"])) for l in lumiose["labels"]]
    for m, (a, al, ay, ar) in enumerate(drawn):
        for b, bl, by, br in drawn[m + 1:]:
            if abs(ay - by) < 3:
                assert ar + 1 <= bl or br + 1 <= al, (a, b)


def test_every_lumiose_label_fits_on_the_map(lumiose):
    columns, _ = lumiose["grid"]
    for i, p in lumiose["places"].items():
        if "at" in p:
            assert p["at"][0] + .5 - label_half_width(p) >= 0 and p["at"][0] + .5 + label_half_width(p) <= columns, i
    for l in lumiose["labels"]:
        x = l["at"][0] + .5
        assert x - caption_half_width(l["n"]) >= 0 and x + caption_half_width(l["n"]) <= columns, l["n"]


def test_lumiose_places_link_to_bulbapedia(lumiose):
    for i, p in lumiose["places"].items():
        assert p["url"].startswith("https://bulbapedia.bulbagarden.net/wiki/"), i


def lumiose_tag_half_width(n):
    """Half a lit (scaled-up) tag, in grid columns: Lysandre Labs drew about 10 columns wide."""
    return (len(n) * .75 + 3) / 2


@pytest.mark.parametrize("tag", LUMIOSE_INSIDE)
def test_each_lumiose_tag_has_room_under_its_spot(lumiose, tag):
    """A tag hangs under its spot (about rows 2 to 4 away), or over it when the spot is in the map's bottom half (the
    app's rule): no other label there, or a lit tag hides it (Lysandre Labs covered Wild Zone 7, Hyperspace Lumiose
    covered Wild Zone 20)."""
    x, y = lumiose["places"][LUMIOSE_INSIDE[tag]]["at"]
    way = 1 if y * 2 < lumiose["grid"][1] else -1
    tl, tr = x + .5 - lumiose_tag_half_width(lumiose["places"][tag]["n"]), x + .5 + lumiose_tag_half_width(lumiose["places"][tag]["n"])
    for i, p in lumiose["places"].items():
        if "at" not in p or not 0 < (p["at"][1] - y) * way <= 5:
            continue
        pl, pr = p["at"][0] + .5 - label_half_width(p), p["at"][0] + .5 + label_half_width(p)
        assert pr <= tl or tr <= pl, i


def test_the_lumiose_name_keeps_the_bottom_right_corner(lumiose):
    """The region name is drawn bottom-right; the Vert caption sat on it."""
    columns, rows = lumiose["grid"]
    drawn = [(p["at"][0] + .5 + label_half_width(p), p["at"][1]) for p in lumiose["places"].values() if "at" in p]
    drawn += [(l["at"][0] + .5 + caption_half_width(l["n"]), l["at"][1]) for l in lumiose["labels"]]
    for right, row in drawn:
        assert not (row >= rows - 4 and right > columns - 16), (right, row)
