import sqlite3
import tempfile
import unittest
from pathlib import Path

from pipeline import download_data


class HistoricalExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = Path(tmp.name)
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.results = "date,home_team,away_team,home_score,away_score,tournament,neutral\n"
        self.shootouts = "date,home_team,away_team,winner\n"
        self.matches = ("match_id,tournament_name,match_date,home_team_name,away_team_name,"
                        "home_team_score,away_team_score,knockout_stage,extra_time,penalty_shootout\n")
        self.goals = "match_id,goal_id,match_period,home_team,away_team\n"

    def export(self):
        for name in ('results', 'shootouts', 'matches', 'goals'):
            (self.raw / f'{name}.csv').write_text(getattr(self, name))
        download_data.import_history(self.db, self.raw)
        return list(self.db.execute('SELECT * FROM matches ORDER BY date'))

    def test_reversed_teams_second_half_stoppage_equalizer(self):
        self.results += '2022-12-01,A,B,2,1,FIFA World Cup,TRUE\n'
        self.matches += "M1,2022 FIFA Men's World Cup,2022-12-01,B,A,1,2,1,1,0\n"
        self.goals += ('M1,G1,"first half, stoppage time",0,1\n'
                       'M1,G2,"second half, stoppage time",1,0\n'
                       'M1,G3,"extra time, first half",0,1\n')
        row, = self.export()
        self.assertEqual(row['regulation_outcome'], 'draw')
        self.assertEqual(row['final_outcome'], 'home_win')
        self.assertEqual((row['regulation_home_score'], row['regulation_away_score']), (1, 1))
        self.assertEqual(row['result_provenance'], 'reconstructed')
        self.assertIn('M1', row['result_ref'])

    def test_ambiguous_and_contradictory_scores_are_excluded(self):
        self.results += ('2022-12-01,A,B,2,1,FIFA World Cup,TRUE\n'
                         '2022-12-02,C,D,2,1,FIFA World Cup,TRUE\n')
        self.matches += ("M1,2022 FIFA Men's World Cup,2022-12-01,B,A,1,2,1,1,0\n"
                         "M2,2022 FIFA Men's World Cup,2022-12-02,A,B,2,1,1,0,0\n"
                         "M3,2022 FIFA Men's World Cup,2022-12-02,C,D,0,1,1,0,0\n")
        first, second = self.export()
        self.assertEqual(first['result_reason'], 'ambiguous')
        self.assertEqual(second['result_reason'], 'conflict')
        for row in (first, second):
            self.assertIsNone(row['regulation_outcome'])
            self.assertEqual(row['final_outcome'], 'home_win')

    def test_2026_verified_results_with_and_without_supplement(self):
        self.results += ('2026-06-11,A,B,1,1,FIFA World Cup,TRUE\n'
                         '2026-06-29,Netherlands,Morocco,1,1,FIFA World Cup,TRUE\n'
                         '2026-06-30,C,D,0,0,FIFA World Cup,TRUE\n'
                         '2026-07-01,E,F,2,1,FIFA World Cup,TRUE\n'
                         '2026-07-02,G,H,2,1,FIFA World Cup,TRUE\n')
        self.shootouts += '2026-06-29,Morocco,Netherlands,Morocco\n'
        (self.raw / 'cup_finals.txt').write_text(
            'Thu Jul 2\n  (81) 13:00 UTC-4  G 2-1 a.e.t. (1-1, 0-1) H  @ Stadium\n')
        group, penalties, pending, unknown, known = self.export()
        self.assertEqual(group['regulation_home_score'], 1)
        self.assertEqual(group['final_outcome'], 'draw')
        self.assertEqual(penalties['final_outcome'], 'away_win')
        for row in (penalties, pending):
            self.assertEqual(row['regulation_outcome'], 'draw')
            self.assertIsNone(row['regulation_home_score'])
        self.assertIsNone(pending['final_outcome'])
        self.assertIsNone(unknown['regulation_outcome'])
        self.assertEqual(known['regulation_home_score'], 1)
        self.assertEqual(known['regulation_outcome'], 'draw')

    def test_schedule_date_offset_is_unique_and_does_not_score_upcoming(self):
        self.results += "2026-06-29,Netherlands,Morocco,1,1,FIFA World Cup,TRUE\n"
        self.shootouts += "2026-06-29,Netherlands,Morocco,Morocco\n"
        self.export()
        self.db.executescript("""
            CREATE TABLE schedule(match_number INTEGER, date TEXT, home_team TEXT,
                                  away_team TEXT, home_score INTEGER, away_score INTEGER);
            INSERT INTO schedule VALUES(75,'2026-06-30','Morocco','Netherlands',1,1),
                                       (76,'2026-06-30','A','B',NULL,NULL);
        """)
        from pipeline.regulation import enrich_schedule
        enrich_schedule(self.db)
        played, upcoming = self.db.execute('SELECT * FROM schedule ORDER BY match_number')
        self.assertEqual(played['final_outcome'], 'home_win')
        self.assertEqual(played['regulation_outcome'], 'draw')
        self.assertIn('shootouts.csv:2', played['result_ref'])
        self.assertEqual(upcoming['participated'], 0)
        self.assertIsNone(upcoming['regulation_outcome'])

    def test_known_league_windows_do_not_extend_to_playoffs(self):
        self.results += ('2023-09-08,Brazil,Bolivia,5,1,FIFA World Cup qualification,FALSE\n'
                         '2024-09-05,A,B,0,1,UEFA Nations League,FALSE\n'
                         '2025-03-23,A,B,0,1,UEFA Nations League,FALSE\n')
        qualifier, league, playoff = self.export()
        self.assertEqual(qualifier['regulation_home_score'], 5)
        self.assertEqual(league['regulation_away_score'], 1)
        self.assertIsNone(playoff['regulation_outcome'])

    def test_features_separate_played_results_and_scores(self):
        self.results += ('2026-06-11,A,B,2,1,FIFA World Cup,TRUE\n'
                         '2026-06-29,A,C,1,1,FIFA World Cup,TRUE\n'
                         '2026-07-03,A,D,1,3,FIFA World Cup,TRUE\n'
                         '2026-07-06,A,E,3,2,FIFA World Cup,TRUE\n')
        self.shootouts += "2026-06-29,A,C,C\n"
        self.export()
        from pipeline.feature_engineering import export_features
        export_features(self.db)
        first, draw, unknown, later = self.db.execute("SELECT * FROM features ORDER BY date")
        self.assertEqual(draw['outcome'], 1)
        self.assertEqual(draw['home_elo'], 1530)
        self.assertAlmostEqual(unknown['home_elo'], 1527.416, places=2)
        self.assertIsNone(unknown['outcome'])
        self.assertEqual(later['home_elo'], unknown['home_elo'])
        self.assertEqual(later['home_days_since_last'], 3)
        self.assertEqual(later['home_form_pts_5'], 4)
        self.assertEqual(later['home_form_gf_5'], 2)
        self.assertEqual(later['home_form_ga_5'], 1)
        self.assertEqual(later['home_form_gd_5'], 1)
        self.assertEqual(later['home_form_results_5'], 2)
        self.assertEqual(later['home_form_scores_5'], 1)
        export_features(self.db, cutoff="2026-07-06")
        self.assertEqual(list(self.db.execute('SELECT * FROM features ORDER BY date')),
                         [first, draw, unknown])

    def test_event_gap_keeps_confirmed_draw_but_no_goals(self):
        self.results += ('2022-12-01,A,B,2,1,FIFA World Cup,TRUE\n'
                         '2022-12-03,A,C,2,1,Friendly,TRUE\n')
        self.matches += "M1,2022 FIFA Men's World Cup,2022-12-01,A,B,2,1,1,1,0\n"
        self.goals += "M1,G1,first half,1,0\n"
        first, later = self.export()
        self.assertIsNone(first['regulation_home_score'])
        self.assertEqual(first['regulation_outcome'], 'draw')
        self.assertEqual(first['result_reason'], 'incomplete_events')
        from pipeline.feature_engineering import export_features
        export_features(self.db)
        later = self.db.execute('SELECT * FROM features ORDER BY date DESC').fetchone()
        self.assertIsNone(later['home_form_gf_5'])
        self.assertEqual(later['home_form_scores_5'], 0)
        self.assertEqual(later['home_form_pts_5'], 1)

    def test_incompatible_shootout_does_not_turn_a_group_game_into_a_draw(self):
        self.results += "2026-06-12,A,B,1,1,FIFA World Cup,TRUE\n"
        self.shootouts += "2026-06-12,A,B,A\n"
        row, = self.export()
        self.assertEqual(row['result_reason'], 'conflict')
        self.assertIsNone(row['regulation_outcome'])
        self.assertIsNone(row['final_outcome'])
