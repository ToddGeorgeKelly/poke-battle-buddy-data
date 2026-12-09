# Poke Battle Buddy data

Usage stats for the Poke Battle Buddy (iOS) Team Builder: the most-used Pokémon in each
competitive format, with their common moves, items, abilities, Tera types, EV spreads, teammates, and checks and counters.

- `meta.json` is what the app downloads (about once a day per device).
- `sets.json` is the most popular set of every Pokémon in each format, for the Pokédex's SET tab (also downloaded at
  most once a day). `meta.json` keeps only the top 50 of the newest month; `sets.json` keeps every Pokémon that reached
  1% usage in some month since 2022-11, with the set from the newest such month and that month (`"mo": "2026-09"`).
  Same fields as `meta.json`, same formats and the same 1500 rating cutoff. `build_sets.py` merges each new month over
  the old file, so a Pokémon missing this month keeps its last set. `build_sets.py --backfill 2022-11` rebuilds it from
  every month since then (it was made that way once).
- `bbr.json` is every Pokémon's BBR (Battle Buddy Rating) in Generations 1–9: one number for how good it is in singles
  battles, on Smogon BSR's scale (average 420). `build_bbr.py` makes it from Pokémon Showdown's data with a one-on-one battle
  simulation of every pair of Pokémon plus stats, typing, abilities and key moves, weighted by how well each part
  predicted Smogon's tiers in Generations 4–9 (code in `bbr/`, copied from the research:
  [BBR research, part 3](https://github.com/ToddGeorgeKelly/Poke-Battle-Buddy-LIVE/blob/main/PokeBattleBuddy/BBR%20Research/BBR_RESEARCH.md)).
  It's only recomputed when Showdown's data (or the model) changes.
  - **The field.** Each generation is rated against its own field, the one the research validated: that gen's tiered
    Pokémon, picked exactly as the research picks them, with that gen's moves, abilities, type chart and mechanics.
    Averages, z-scores and the 420/120 scale all come from that field, so a field Pokémon gets the research's own number
    for that gen; the 11 weights are the same in every gen. In Gen 9 every Showdown Pokémon (about 1,300, including
    past-gen forms like Megas) is rated: Pokémon in Gen 9 use their Gen 9 moves, Pokémon not in Gen 9 use moves from
    every generation (National Dex). Gens 1–8 rate the Pokémon in that gen's games, NFEs and untiered ones included.
  - **Gens 1–3.** The research fitted and checked the model on Gens 4–9 only; Gens 1–3 use the same weights with
    their own mechanics: a move's type decides whether it's physical or special, Gen 1 has 15 types (one Special stat,
    which Showdown's data gives as equal Sp. Atk and Sp. Def), Gen 1–2 Pokémon have no abilities (so the ability parts
    add nothing), and Stealth Rock (Gen 4) counts for nothing. Checked against Smogon's tiers in those gens (rank
    correlation over each field, model not refitted): Gen 1 0.78, Gen 2 0.85, Gen 3 0.81, against 0.58, 0.80 and 0.81
    for Gen 4's ratings, which the app used for them before.
  - **Shape.** Gen 9 is at the top level (`ratings`, `unrated`), as it was before the older gens, so older app versions
    keep working. Gens 1–8 are under `gens`, keyed by the gen as a string, each with its own `ratings` and `unrated`:
    `{"schema": 1, "model": …, "source": <Showdown commit>, "built": …, "ratings": {…}, "unrated": […],
    "gens": {"1": {"ratings": {"mewtwo": 864, …}, "unrated": ["ditto", "smeargle"]}, …, "8": {…}}}`.
    Keys are Showdown IDs; ratings are whole numbers from 0 to 999. A Pokémon missing from a gen's `ratings` isn't in
    that gen's games (or is unrated).
  - **Forms.** Palafin gets Palafin-Hero's rating and Terapagos gets Terapagos-Terastal's (they always battle in those
    forms), in every gen that has them.
  - **Unrated.** `"unrated": ["ditto", "smeargle"]` lists Pokémon no model of stats and learnsets fits (Imposter, Sketch);
    they're left out of `ratings`. `built` is a UTC timestamp (`2026-10-27T18:04:00Z`), so a same-day rebuild sorts later.
  - **Data.** `node bbr/export_showdown.mjs ps/data gen` turns a checkout of Showdown's `data/` (with `data/mods/gen1`–`gen8`)
    into `gen/gen1.json` … `gen9.json`, each gen's mods applied the way the research's `load.mjs` does;
    `python3 build_bbr.py --data gen --source <commit>` rates every gen (about half an hour). Gens 1–3 are only
    exported, and rated, when the checkout has `data/mods/gen1`–`gen3`; without them bbr.json has Gens 4–9.
  - **Tests.** Set up once with `python3 -m venv .venv && .venv/bin/pip install numpy pytest` (`.venv` is gitignored),
    then `.venv/bin/python -m pytest tests` (fast: field selection per gen, forms, unrated list, file shape,
    the per-gen export, plus meta.json's output and sets.json's merging). `pytest --runslow tests/test_parity.py`
    (about 20 minutes) checks that production matches the research's ratings in every gen
    (`tests/fixtures/research_gen<g>_ratings.json`, made by `tests/fixtures/research_ref.py`); it needs the research's
    `gen4.json` … `gen9.json` (`BBR_RESEARCH_GEN`, default `/tmp/bbr/gen`). `pytest --runslow
    tests/test_pkhex_shiny_locks.py` (a few seconds, network) checks catch.json's shiny locks against PKHeX (see catch.json).
- `forms.json` is the form dex (about 56 KB): every species' collectable forms and gender looks, which games have each
  form, and which can't be had shiny. `python3 build_forms.py` builds it from pinned commits of PokeAPI's CSVs and
  sprite repo, Pokédex Tracker's seeds and Showdown's formats-data (commits at the top of `build_forms.py`, written to
  `sources`), Showdown's sprite folders as they are that day, and two hand-written files in `forms/`. It rewrites the
  file only when something besides `built` changed.
  - **Shape.** `{"schema": 1, "built": …, "sources": {"pokeapi", "sprites", "pokedextracker", "showdown": <commit>},
    "gender": {"n": [genderless species], "m": [male only], "f": [female only]}, "species": {<PokeAPI species name>:
    {"n": 666, "gd": true, "forms": [{…}, …]}}, "shiny": {"never": [keys], "locked": {key: [game ids]}}}`. A species
    not in `gender` can be either gender. `species` lists only species with two or more forms or a gender difference
    (Spinda gets none); `gd` means a visible gender difference (PokeAPI's `has_gender_differences`, 102 species). The
    species' own form is first, then PokeAPI's order.
  - **A form.** `k` is the catch-log key. A Pokémon's default form goes by its PokeAPI Pokémon name, so the app's
    existing keys stay valid (`vivillon`, `raichu-alola`, `meowstic-female`); any other form goes by its PokeAPI form
    name (`vivillon-polar`). `l` is PokeAPI's English form name ("Polar Pattern"). `s` is the Showdown sprite name
    (`home/`, `ani/`), missing when Showdown has none (then use PokeAPI's). `p` is the PokeAPI sprite name
    (`666-polar`, `10100`), missing for the species' own form, whose sprite is its dex number. Flags, left out when
    false:
    - `f`: a female sprite exists, so the form gets a ♀ mark.
    - `g`: `"m"` or `"f"`, the form is one gender only (caps, Cosplay Pikachu, and the rows of Meowstic and the other
      species split by gender).
    - `ev`: event-only.
    - `h`: a look-alike or held-item form (Scatterbug and Spewpa patterns, Mothim cloaks, Arceus, Silvally and Genesect
      types, Xerneas Active…), shown only when the player turns them on.
    - `r`: already its own row in the app's Pokédex list (regional forms, Rotom, Therians, fusions, caps…). It's still
      listed so the form bar shows it; it uses the same key, so a mark isn't counted twice.
  - **Games** use the app's game ids, newest first, plus `home`.
    - No `c`: the form is wherever its species is.
    - `c`: the games it can be caught or received in (an empty list means none). The form is then only in `c` and `t`.
    - `t`: games it can only be transferred or traded into.
    - `x`: games that have the species but not this form.
    - `nh`: it can't go to HOME. Every other form can.
    - Regional forms get `c` from Pokédex Tracker's locations (a "Transfer…" location doesn't count). They get `t` for
      each HOME game whose Showdown data has the form when Tracker has nowhere to get it there. For example, Alolan
      Raichu is `"t": ["scarlet-violet"]`.
  - **Left out:** battle-only forms, Megas, Primals, Gigantamax, Totems, Eternamax, Minior's Meteor shell, Koraidon's and
    Miraidon's ride modes, and Arceus's ??? type. Pyroar's, Frillish's and Jellicent's female forms are left out too,
    because their ♀ marks cover them. The lists are at the top of `build_forms.py`.
  - **Hand-written** (`forms/`, one entry per line):
    - `form_games.json`: per-game exceptions (`c`, `t`, `x`, `nh`) for cosmetic and event forms.
    - `shiny_locks.json`: `"never": true` or `"locked": [games]`. The per-encounter source of shiny locks is
      catch.json's `catch/shiny_locks/`; `tests/test_published_catch.py` keeps the two in step (below).
    - Each entry has `verified` and a `note`, which aren't shipped. They were checked against Serebii, Bulbapedia, PokéPC
      and news posts, and nothing was copied from them. The build fails on a key that isn't a tracked form or on an
      unknown game id.
  - **Tests.** `tests/test_build_forms.py` (fixtures in `tests/fake_forms.py`, no network). `tests/test_published_forms.py`
    checks the built file: Vivillon has 20 patterns, Unown 28, Alcremie 63, there are no Megas, Gigantamax or Totems, no
    Spinda, and Alolan Raichu is transfer-only in Scarlet / Violet.
- `breeding.json` is the breeding section's data (about 1 MB, 260 KB gzipped): every species' egg groups, gender
  ratio, hatch cycles and baby facts, and for each game with breeding, every egg move with who learns it and how. The
  app works out egg move partners itself from that. `python3 build_breeding.py` builds it from PokeAPI's CSVs and
  Showdown's learnsets at the commits at the top of the script (written to `sources`); it rewrites the file only when
  something besides `built` changed.
  - **Shape.** `{"schema": 1, "built": …, "sources": {"pokeapi", "showdown": <commit>}, "species": {<PokeAPI species
    name>: {…}}, "games": {<game id>: {…}}, "pk": [Pokémon names]}`.
  - **A species.** `eg`: egg groups (PokeAPI's names: `monster`, `water1`, `ground` is Field, `humanshape`, `ditto`,
    `no-eggs` is Undiscovered…). `g`: gender rate in eighths female, −1 genderless. `h`: hatch cycles. Left out when
    they don't apply:
    - `b`: a baby. `i`: the incense a parent must hold for its Egg to hatch into this baby (the 9 incense babies).
      `bp`: for a baby, the evolutions to breed to get it.
    - `o`: the species its Eggs hatch into, when not itself (Raichu's hatch Pichu; Manaphy's Phione). Without the
      incense, an incense line's Eggs hatch into the stage after the baby (Snorlax's hatch Snorlax).
    - `ao`: species its Eggs can also hatch into (Nidoran ♀: Nidoran ♂; Illumise: Volbeat).
  - **A game** uses the app's game ids (HOME isn't one). `gen`; `br`: whether it has breeding (not Red / Blue, Yellow,
    Let's Go, Legends: Arceus or Z-A). A breeding game also has:
    - `em`: every egg move there, `{move: {method: [indexes into pk]}}`. Methods: `e` egg move, `l` level-up, `m` TM,
      `t` tutor. Moves are PokeAPI names; Pokémon are PokeAPI Pokémon names (forms have their own learnsets). A game
      includes its DLC (Sword / Shield's Isle of Armor and Crown Tundra, Scarlet / Violet's Teal Mask and Indigo
      Disk). Light Ball's Volt Tackle isn't listed, and nor are PokeAPI's "egg moves" for Pokémon that can't hatch
      (legendaries such as Entei).
    - `r`: hints for the app's partner rules. `father`: only the father passes egg moves; `tm`: he passes TM moves
      too (Gens 2–5); `tutor`: and tutor moves (Crystal); `mirror-herb`: any Pokémon that knows the move can pass it
      at a picnic with a Mirror Herb (Scarlet / Violet). Gen 6+ games have no `r`: either parent passes egg moves.
  - **The Showdown check.** Scarlet / Violet's and BDSP's egg moves are checked against Showdown's (`9E`, and the
    `gen8bdsp` mod); the build fails on a disagreement. Showdown lists egg moves on first stages only, so evolved
    Pokémon are compared only where Showdown has them, and a form Showdown files under its species is compared with
    the species. The 19 real disagreements (Zangoose, Cramorant, Plusle, Minun, Fomantis, Noibat, Rockruff) are in
    `ALLOWED` in `build_breeding.py`; breeding.json keeps PokeAPI's. An allowance that no longer disagrees fails the
    build too, so the list stays current when a commit is bumped.
  - **Tests.** `tests/test_build_breeding.py` (fixtures in `tests/fake_breeding.py`, no network).
    `tests/test_published_breeding.py` checks the built file: the 9 incense babies, Manaphy's Eggs, the games without
    breeding, Crystal's tutor rule, and no egg moves for legendaries.
- `catch.json` is where each Pokémon can be caught in each game, how each game has it, and each game's shiny odds,
  methods and locks (about 880 KB, 185 KB gzipped; the shiny part is about 60 KB of it). `python3 build_catch.py` builds it from PokeAPI's encounter CSVs (Red / Blue through Black 2 / White 2) and
  Pokédex Tracker's `seeds/locations.csv` (X / Y through Legends: Z-A, Sword / Shield included), at the same pinned
  commits as forms.json (written to `sources`), plus the hand-written shiny files in `catch/`; it rewrites the file
  only when something besides `built` changed.
  - **Shape.** `{"schema": 1, "built": …, "sources": {"pokeapi", "pokedextracker"}, "pk": [Pokémon names], "loc":
    [places], "m": [methods], "c": [conditions], "cs": [[indexes into c]], "games": {<game id>: {…}}, "shiny": {…}}`.
    Pokémon are PokeAPI Pokémon names (forms have their own: `raichu-alola`), in PokeAPI's order. The string tables
    are English and sorted; `cs[0]` is the empty condition set. Keys are written sorted, so read the games in the app's own order.
  - **A game** uses the app's game ids (HOME isn't one). `src`: `pokeapi` or `pokedextracker`. `v`: its versions
    (`["red", "blue"]`; an expansion pass counts as its version, Mega Dimension as Legends: Z-A). `a`: how the game
    has each Pokémon, `{status: [indexes into pk]}`, each Pokémon under one status, the best one:
    - `c` caught or received there (any encounter, gift, in-game trade, raid…), `e` evolved from one the game has,
      `b` bred from one the game has, `t` traded in from another game, `ev` from an event only, `x` transferred in
      (from an older game, HOME, GO or the Poké Ball Plus). A Pokémon not listed isn't in the game (or no source
      says how to get it).
    - For Pokédex Tracker games these come from Tracker's wording ("Evolve Pikachu", "Breed Pikachu", "Trade from
      Y", "Event Only", "Transfer required", "Currently unavailable"); a version exclusive is `c`, with its
      versions on its rows. Gigantamax entries count for the species. For PokeAPI games, they're worked out: `c` for
      an encounter, then `e` for an evolution (not one from a later generation, nor Magnezone, Probopass, Leafeon or
      Glaceon in HeartGold / SoulSilver), then `b` for a first stage whose evolution the game has and can breed (not
      Red / Blue or Yellow). PokeAPI games have no `t`, `ev` or `x`: PokeAPI doesn't say.
  - **`en`**, the encounters, one row of whole numbers per way to catch a Pokémon, sorted:
    - PokeAPI games: `[pk, loc, m, chance, min level, max level, cs, versions]`, e.g. Pikachu in Red / Blue's
      Viridian Forest, walking in tall grass, 5%, Lv 3–5, no conditions, both versions. Slots of the same Pokémon,
      place, method, conditions and version are merged: their chances add up and the levels span them. Gifts and
      other methods without a rarity have chance 0. Conditions are PokeAPI's: time of day, season, swarm, radio,
      Poké Radar, the Game Boy Advance game in slot 2, story progress….
    - Pokédex Tracker games: `[pk, loc, versions]`. Tracker has no methods, chances or levels; its places carry what
      it has ("Paniola Town - Fish (SOS only)", "Max Raid Battles: Workout Sea").
    - `versions` is a bit mask over the game's `v` (1 the first version, 2 the second, 3 both).
  - **`shiny`**, hand-written: `{"games": {<game id>: {…}}, "status": {<key>: {"status", "how"}}, "hunt_schema": 1}`.
    `hunt_schema` is the version of the methods' optional `hunt` (below). The file's top-level `schema` stays 1: the
    app refuses a file with a higher schema, and `hunt` is an optional addition older apps ignore.
    - **A game:** `{"shiny": false}` for Red / Blue and Yellow. Otherwise `base` (8192 to Black 2 / White 2, then
      4096), `charm` (`{"extra": rolls it adds, "how": how to get it}`, absent in games without one), `methods`, `best`
      (the id of the method to suggest), and, when it has any, `rules` and `locks`.
    - **A method:** `id`, `name`, `plain` (one line for new players), `detail` (the mechanics), and one kind of odds:
      `rolls` (total tries, each at 1/base; the chance is 1 − (1 − 1/base)^rolls), `one_in` (a flat 1-in-N chance:
      the Gen 4 Poké Radar, Dynamax Adventures, Gen 2 breeding…) or `steps` (a chain or level: `{"at": 40 or "when":
      "Perfect entry", "rolls" or "one_in"}`). `charm_rolls` / `charm_one_in` are the odds with the Shiny Charm; when
      they're missing the charm doesn't help that method. `approx: true` marks a rounded "about 1 in N" whose formula
      isn't settled (US / UM Ultra Wormholes). `needs` is what unlocks it, when that's another game's save data or an event
      item. `steps` stays a short summary for display (the app shows the last step as the method's best odds); the
      Shiny Hunt counter reads `hunt`.
    - **`hunt`** (optional, on a count- or state-driven method): the odds the Shiny Hunt counter shows at any count.
      - `count`, what one tap counts: `chain` (Poké Radar, chain fishing, SOS, DexNav), `combo` (Let's Go), `battled`
        (Sword / Shield's Number Battled), `cleared` (Scarlet / Violet outbreak), `encounters` (one Pokémon, horde or
        spawn checked; the odds don't change with it). **A count is the completed links before this encounter**, as the
        games' code reads it: the first Radar patch of a chain is count 0, the hook after 7 in a row is count 7.
        `count_label` is a short label for it. `max`: the game's counter stops there (the odds already stopped
        improving). `wrap`: the count goes back to 0 at this number (Sun / Moon's SOS chain is a byte: 256).
      - `per`, what the odds are for: `encounter`, `patch` (one shaking Poké Radar patch, **not** one Radar use: up to
        4 patches shake), `horde` (all 5 of a horde), `hook`, `ally` (a called SOS ally), `brilliant` (a Brilliant
        Pokémon only), `spawn` (an overworld spawn), `egg`. `per_label` says it in a line.
      - `by_count`: segments rising by `from`; count c uses the last segment with `from` ≤ c. Below the first
        `from` the method can't give a shiny yet (Sword / Shield's Brilliants need 1 battled). A segment has `rolls`
        (tries at 1/base) or `one_in` (a straight 1-in-N), and `charm_rolls` / `charm_one_in` when the Shiny Charm
        changes it (missing: the charm doesn't help, as on every Poké Radar patch). A value is a number or
        `{"start": a, "per_count": b}` = a + b × c (only before the last segment). X / Y Poké Radar:
        `[{"from": 0, "rolls": 1, "charm_rolls": 3}, {"from": 1, "one_in": {"start": 8100, "per_count": -200}},
        {"from": 40, "one_in": 100}]`; chain fishing: `rolls` `{"start": 1, "per_count": 2}` from 0, 41 from 20.
        BDSP's Poké Radar is a full table, one segment per chain 0–40.
      - `states` (only with `rolls`): toggles or levels the player sets, each `{"id", "name", "default", "options":
        [{"id", "name", "add_rolls", "charm_add_rolls", "first_guaranteed"}]}`. The chosen option adds `add_rolls`
        (`charm_add_rolls` instead with the charm, when given: in Legends: Arceus the charm needs research level 10,
        so "Below level 10" adds 1 with it). `first_guaranteed`: the first matching Pokémon is shiny, then the rolls
        apply (Legends: Z-A Sparkling Power level 3). Let's Go's `catch-combo` and `catch-combo-lure` share one
        `by_count` with a `lure` state (off / on by default); Scarlet / Violet's `outbreak`, `outbreak-sparkling` and
        `sparkling-power` share a `sparkling` state (none / 1 / 2 / 3), added to the outbreak's cleared count.
      - `dexnav` instead of `by_count` (OR / AS DexNav, two numbers: the chain c and the species' search level L,
        which goes up `level_per_count` per Pokémon of it met, to `level_max`): points = `start` + `per_level` × L of
        the last `points` entry with `from` ≤ L; chance per check q = ceil(points ÷ `points_per_chance`) ÷
        `chance_in`; checks = `checks` (`charm_checks`) + the `chain_bonus` checks whose `at` is c; a boost adds
        `boost_checks`, forced when c > 0 and (c + 1) is a multiple of `boost_every`, else with chance
        `boost_chance`; then the normal `rolls` (`charm_rolls`). Shiny chance = 1 − miss × (1 − 1/base)^rolls, where
        miss = (1 − q)^(checks + boost) on a forced boost, else (1 − p)(1 − q)^checks + p(1 − q)^(checks + boost).
      - `build_catch.hunt_one_in(base, hunt, count, charm, states, level)` is the reference calculation.
    - **Example:** Diamond / Pearl's Masuda Method is `{"id": "masuda", "rolls": 5, …}`: 5 tries at 1/8192, about
      1 in 1,639.
    - **`rules`** cover many encounters at once (`{"id": "trades", "plain": "Pokémon from in-game trades are never
      shiny…"}`; B2W2's Hidden Grottoes, Legends: Arceus's statics).
    - **`locks`**, by the app's Pokémon / form keys (PokeAPI names, as in pk and forms.json): `{"lock", "encounter"}`
      plus `needs` when it applies. `never`: every encounter of it in this game is shiny-locked (eggs bred from it
      aside); `partial`: one is, others can be shiny; `always`: the named encounter is always shiny (the red
      Gyarados); `open`: can be shiny, listed to say so (BDSP's Arceus needs Legends: Arceus save data; OR / AS's Lati
      gift).
    - **`status`**, species-wide, by species name or form key: `never` (never released shiny), `event` (only from an
      event, GO included), `home-reward` (a Pokémon HOME Pokédex reward, permanent: Keldeo, Meloetta, Volcanion,
      Meltan), `go` (only from Pokémon GO: the Galarian birds). A Pokémon not listed is normal. `how` says where the
      shiny comes from. Form-level never-shiny forms (cap Pikachu, Ash-Greninja…) stay in forms.json.
  - **Hand-written** (`catch/`, one entry or method per line, keys sorted): `shiny_rules/<game id>.json` (one per game),
    `shiny_locks/<game id>.json` (games with locks; `_rules` holds the rules) and `shiny_status.json`. Each entry, each
    method and each charm has `verified` (`datamine`: read in a decompilation, PKHeX or a reverse-engineering
    write-up; `multiple`: two or more sources agree; `single`: one source, or inferred) and a `note` (sources and
    doubts). A method may also give the 1/N it was written from (`odds`, `charm_odds`) to check its rolls. None of
    these are shipped. Sources and the settled disputes are in the app repo's `BBR Research/SHINY_RULES_RESEARCH.md`.
    The odds and locks were checked against pret's decompilations, PKHeX, Serebii and others; nothing was copied from
    them (PKHeX is GPL), and Bulbapedia text isn't bundled. The build fails on a missing or unknown game, a key that
    isn't in pk or forms.json (or, for status, a species), rolls that don't match the written 1/N, a `verified` level
    that isn't one of the three, a missing note, plain or detail line, a `best` that isn't a method, charm odds in a
    game with no charm, locks in a game with no shinies, or a never-shiny species that's shiny-able somewhere. A
    `hunt` also needs `verified` and a `note`, a known `count` and `per`, rising segments with one kind of odds and
    sensible values at both ends, states only on rolls, and each `at` step of its method must equal the hunt at that
    count (default states).
    The Sword / Shield Alola-starter and Alolan-form gifts that PKHeX lists as locked are left out: no in-game source
    was found.
  - **Tests.** `tests/test_build_catch.py` and `tests/test_build_catch_shiny.py` (fixtures in `tests/fake_catch.py`
    and `tests/fake_shiny.py`, no network). `tests/test_published_catch.py` checks the built file: every index and key
    resolves, Pikachu in Viridian Forest, Hoothoot at night in Diamond / Pearl, Dunsparce's swarm, version exclusives,
    some evolve, breed, event and transfer-only Pokémon, Gen 4 Masuda at 5 rolls, Z-A's charm at 1 in 1,024, the
    egg-charm quirk (2 tries from X / Y on, 3 in B2W2), every hunt's odds at known counts (the Radar formulas and
    BDSP table, chain fishing, hordes, DexNav, SOS and Sun / Moon's wrap, Let's Go's Lure, Brilliant from 1 KO,
    outbreak + Sparkling Power, Legends: Arceus research, Z-A's level 3), the red Gyarados, Snacksworth's locked legendaries, BDSP's Arceus, Keldeo's HOME reward. It also
    keeps forms.json in step: every forms.json lock is a `never` lock here, no never-shiny form is shiny-able here,
    the never-shiny species match forms.json's never list, and an alternate form locked here is locked in forms.json
    too, apart from the listed exceptions (eggs can be shiny; or a gap left for a decision).
  - **PKHeX check** (slow, opt-in): `pytest --runslow tests/test_pkhex_shiny_locks.py` downloads PKHeX's encounter
    files at a pinned commit into a new temp folder, reads them only as text, and compares, per game and species, its
    `Shiny.Never` / `Shiny.Always` gifts and statics (trades aside) with our locks. Differences we accept are listed
    with the reason in the test (`ACCEPTED`); any other fails it with a report. PKHeX files are never shipped or
    committed.
- `places.json` is each region's places for the app's own schematic map at the top of WHERE TO FIND (about 13 KB):
  towns, routes, caves, buildings and areas, which connects to which, a rough grid spot for each, and which catch.json
  place names belong to which place, so the app can light every place a Pokémon is found. Only Kanto's mainland so
  far (Red / Blue, Yellow, FireRed / LeafGreen, Let's Go); FR / LG's Sevii Islands get their own map later.
  `python3 build_places.py` checks the hand-written `places/<region>.json` and publishes it; it rewrites the file only
  when something besides `built` changed. Items, NPCs and trainers per place may join it later.
  - **Shape.** `{"schema": 1, "built": …, "regions": {"kanto": {"name": "Kanto", "grid": [22, 21], "games": [game
    ids], "places": {<id>: {…}}, "links": [[a, b, <route id or null>]], "alias": {<catch.json place name>: <id>}}}}`.
  - **A place.** `n` its English name, `k` its kind (`town`, `route`, `sea` for a sea route, `cave`, `building`,
    `area` for a forest or the Safari Zone), `url` its Bulbapedia page (the app links to it). A top-level place has
    `at`, `[column, row]` on the region's `grid` (0-based, west to east and north to south; no two share a spot); a
    building inside a town has `in`, the town's id, and no `at` (draw it as a tag on its town). Routes are places
    too: their `at` is where the route's number pill sits, and it doubles as the bend where a route turns. A town
    may have `"big": true` (Kalos's Lumiose City, where five routes meet) to be drawn as a larger tile; only a town
    may be big and the value must be `true`. It ships inside the place, so older app versions just ignore it.
  - **Labels** (optional, shipped only when a region has them): `"labels": [{"n": "Melemele Island", "at": [column,
    row]}]` is text drawn on the map that isn't a place, like Alola's four island names. Each needs a name and a spot
    on the grid that no place (or other label) has. Older app versions just ignore the key.
  - **Links** are the lines to draw, each once, in either direction: `["pallet-town", "route-1", "route-1"]`. The
    third value is the route the line is part of (light it with that route), or `null` for a way through that isn't
    a route (a cave mouth, the Underground Paths, Diglett's Cave, Victory Road to the Plateau, the Power Plant's
    water). Every top-level place can be reached from Pallet Town.
  - **Aliases** map every catch.json place name of the region's games to a place: floors and areas fold into their
    place (`Mount Moon (B1F)` and `Mt. Moon` → `mt-moon`; `Road 2 (north, towards Pewter City)` → `route-2`), and
    gifts and trades go to the most specific place there is (`Saffron City Fighting Dojo Gift` → `fighting-dojo`,
    `Cerulean City Trade` → `cerulean-city`). A name not in `alias` isn't on this map.
  - **Per-game aliases** (optional, shipped only when a region has one): `"game_alias": {<game id>: {<name>: <id> or
    null}}` overrides `alias` for one of the map's games, where a name the games share means another place there, or
    none (`null`: the row isn't on the map). Hoenn: R/S's `Team Magma Hideout` → `magma-hideout-lilycove` (on
    Lilycove's coast, where the Aqua Hideout is; from Emerald on it's in Jagged Pass); OR/AS's `Mirage Island` →
    `null` (any Mirage spot, not R/S/E's island off Route 130). The build fails on a game the map isn't for, an
    unknown id, or a name that's also skipped.
  - **Hand-written** (`places/kanto.json`, one place or link per line). Facts only: places, connections and spots come
    from written route descriptions and the app's own mockup, never traced from a map image or taken from a game's
    data (or a decompilation's map grid); no map is bundled or linked. `skip` (not shipped) lists the catch.json
    names that belong to no place on this map, each with why: the Sevii Islands, "Roaming Kanto", PokeAPI's
    "1091". An entry also covers its floors (`Lost Cave` covers `Lost Cave (room 1)`). The build fails on an unknown
    id in a place, link or alias, a link labelled with a place that isn't a route, a doubled link, two places on one
    spot, a spot off the grid, a place that can't be reached, a URL that isn't a Bulbapedia wiki page, or a name both
    aliased and skipped.
  - **Tests.** `tests/test_build_places.py` (the checks, on a tiny region). `tests/test_published_places.py` checks the
    built file matches a fresh build, Routes 1–25 are there (19–21 at sea), every place name in catch.json's four
    Kanto games maps to a place or is skipped, every alias and skip entry is a real catch.json name (so the list
    can't go stale), no alias is a Sevii name, and the tricky names map where they should.
- `build_meta.py` builds meta.json. A [GitHub Action](.github/workflows/update.yml) runs it (and `build_sets.py`) every day, finds the newest month,
  generation and most-played VGC/Champions formats on its own, and commits only when something changed.

## Credits

- Usage statistics: [Smogon University](https://www.smogon.com/stats/), from battles on [Pokémon Showdown](https://pokemonshowdown.com/).
- Tiers, Pokémon, move and ability data for BBR: [Pokémon Showdown](https://github.com/smogon/pokemon-showdown) (MIT license).
- Forms, genders and sprite names in forms.json: [PokéAPI](https://github.com/PokeAPI/pokeapi) (BSD-3-Clause license),
  Copyright (c) © 2013–2023 Paul Hallett and PokéAPI contributors; and the [PokéAPI sprites](https://github.com/PokeAPI/sprites) repo (CC0).
- Regional forms per game in forms.json: [Pokédex Tracker](https://github.com/pokedextracker/pokedextracker.com) seed
  data (MIT license), Copyright (c) 2016 Pokédex Tracker.
- Species breeding facts and egg moves in breeding.json: [PokéAPI](https://github.com/PokeAPI/pokeapi)
  (BSD-3-Clause license), checked against [Pokémon Showdown](https://github.com/smogon/pokemon-showdown)'s learnsets
  (MIT license).
- Encounters (Red / Blue through Black 2 / White 2) in catch.json: [PokéAPI](https://github.com/PokeAPI/pokeapi)
  (BSD-3-Clause license), Copyright (c) © 2013–2023 Paul Hallett and PokéAPI contributors.
- Locations and availability (X / Y through Legends: Z-A) in catch.json: [Pokédex Tracker](https://github.com/pokedextracker/pokedextracker.com)
  seed data (MIT license), Copyright (c) 2016 Pokédex Tracker.
- Which forms each HOME game accepts, and sprite names, in forms.json: [Pokémon Showdown](https://github.com/smogon/pokemon-showdown) (MIT license).
- Places in places.json: our own table, written from route descriptions; each place links to its page on
  [Bulbapedia](https://bulbapedia.bulbagarden.net/) (nothing from it is bundled).

Pokémon is © Nintendo, Creatures Inc. and GAME FREAK inc. This project isn't affiliated with them, Smogon or Pokémon Showdown.
