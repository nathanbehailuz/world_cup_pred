# Regulation evidence in v2

The December 2026 import contains 50,088 distinct historical fixtures with scores or documented score conflicts. Only **2,361** have verified regulation outcomes. This is a selective sample, heavily weighted towards Europe, South America and World Cup qualifiers who reached the tournament. Performance on these matches does not estimate worldwide performance. Training and evaluation apply further temporal and competition filters.

| Historical subset | Verified | Basis |
| --- | ---: | --- |
| Men's World Cup through 2022 | 962 | 890 direct, 72 reconstructed |
| Men's World Cup 2026 | 104 | 72 group fixtures by rule, 32 direct knockout records |
| CONMEBOL World Cup qualifying | 683 | Round robin |
| UEFA Nations League | 612 | League phase only |

The historical table and serving schedule share the 104 World Cup 2026 fixtures. Count each once. All 104 have separate regulation and final results in this import. Two 1934 Italy–Spain fixtures a day apart fall inside one another's matching window. Both remain ambiguous. Two conflicting Tahiti–New Caledonia rows on 1974-02-17 count as one participation, with blank scores and references to both raw rows.

## Reproduce

Run from the repository root with the v2 dependencies installed.

```sh
export WC_MODEL_VERSION=v2
python -m pipeline.download_data --force
python -m pipeline.feature_engineering
python -m unittest discover -s tests -p test_regulation.py
```

Downloads use upstream branch heads, which may change. Preserve the entire `artifacts/v2/data/raw` directory before refreshing. For an offline rebuild, replace the download command with `python -m pipeline.download_data --raw-dir PATH_TO_SAVED_DIRECTORY`. The schedule is a separate input. The measured schedule used the existing 104-row inference snapshot. The full local database carries source references in both `matches` and `features`. These SHA-256 hashes identify the files used for this audit.

```text
4fbe990b7f42bb8af00d1587af09359ecfdb4ee4101bb44fda0eb336fc1e5be3  goals.csv
037f718764758e7dda3a2918276f85fa8389af1d50999d2a480c8a6a49408875  matches.csv
c1773d3e75629ceaa8215f09173f00a9053c04ecfb6bd1beb0b76080b1528dfb  results.csv
15b2015cbdf8c4cb35f1a529e7769ee8ef2314ba575cb036512a3f49e993d23e  shootouts.csv
03631f10fff8a3a9c485d866c98fb099f8d2612e97a034c64c28c7d189dd5949  cup_finals.txt
```

## How to audit a row

* [International football results](https://github.com/martj42/international_results) supplies on-field scores including extra time, excluding shootout kicks. Source references use CSV record numbers counting the header. A unique shootout on the same local date and normalized pair supplies the winner. An unknown winner remains pending on a level knockout. A non-level score alone supplies no duration evidence. Aggregate ties and other competitions without documented rules get no inferred regulation label.
* [The Fjelstul World Cup Database](https://github.com/jfjelstul/worldcup) supplies match IDs, stages, extra-time flags and goal periods. The import restricts matches to the men's tournament, matches both teams in either orientation, allows one calendar day for date conventions, requires one candidate and checks oriented on-field scores. Historical aliases follow the results feed, including Yugoslavia as Serbia for 1998. All 964 men's match records were considered. For extra time, unique goal IDs, scoring sides, recognized periods and totals by side must reconcile. The first and second halves include their own stoppage periods. Extra-time periods, their stoppage periods and shootout kicks contribute nothing to regulation goals. If events are incomplete, confirmed single-match knockout extra time still establishes a draw. Contradictions are flagged.
* [OpenFootball 2026 finals](https://github.com/openfootball/worldcup/blob/master/2026--canada-usa-mexico/cup_finals.txt) supplies public-domain knockout results. The parser accepts a completed regular score with half-time score or the explicit regulation pair in parentheses following an extra-time score. Unrecognized lines cannot supply goals. Group fixtures through June 27 local time need no extra-time adjustment. Schedule match numbers 1–72 are group fixtures. The UTC schedule allows a one-day shift from the local results date, so match 75 on June 30 links to Netherlands–Morocco on June 29. Stage and oriented scores must agree. A level knockout without a verified score still establishes a draw.
* [FIFA's South American qualifying format](https://www.fifa.com/en/tournaments/mens/worldcup/articles/south-america-conmebol-qualifying-qualifiers-dates-teams-places-world-cup-2026) supports league results between two CONMEBOL members from April 1996 through September 2025. Intercontinental playoffs are excluded. UEFA league windows cover [2018](https://editorial.uefa.com/resources/0253-0d7b1a5cf6c1-fd437ddf0610-1000/uefa_nations_league_league_phase_draw_press_kit.pdf), [2020](https://www.uefa.com/uefanationsleague/news/0258-0e2c81a543f9-6ea26061c2b5-1000--nations-league-draw-all-the-details/), [2022](https://www.uefa.com/uefanationsleague/news/026e-13698f20e8cb-8372848125f5-1000/) and [2024](https://www.uefa.com/uefanationsleague/news/028a-1a1579c12dec-5cadac35d0a0-1000--nations-league-draw-live-from-18-00-cet/). No rule is assumed for other tournaments, friendlies, qualifiers or playoffs.

The rolling windows contain the last five or ten participations. Counts ending in `form_results_5` and `form_scores_5` give the numbers that contributed to points and goals respectively, with parallel ten-match fields. A window with zero eligible observations has a null total. Ratings, points and goals are calculated before applying the day's results. All confirmed participations advance the rest clock.

## Attribution

The Fjelstul World Cup Database is © Joshua C. Fjelstul, Ph.D., [source repository](https://www.github.com/jfjelstul/worldcup), licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode). Changes include selecting men's matches, normalizing names, reconciling fixtures and reconstructing scores from goal events. Adapted database material carries the same license. Retain attribution, source, change notice and share-alike terms when redistributing it. The upstream raw files are excluded from version control.
