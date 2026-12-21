"""Checks of every game of each season downloaded into data/, one season per test
id: pytest tests/test_season.py -k 2003 checks only 2003."""

import json

import pytest

from football_graphs.build import INDEX_COLUMNS
from football_graphs.data import add_time_column, add_yards_column, in_game_order, load_season
from football_graphs.game import COLUMNS, game_data

from conftest import DATA_DIR

pytestmark = pytest.mark.slow

SEASONS = sorted(int(path.name[13:17]) for path in DATA_DIR.glob('play_by_play_*.csv.gz'))


@pytest.fixture(scope='module', params=SEASONS or [pytest.param(None, marks=pytest.mark.skip(
    reason='no downloaded play-by-play in data/'))], ids=str)
def games(request, teams):
    """A season's games as {old_game_id: (rows, game_data)}"""
    games = {}
    columns = list(dict.fromkeys(COLUMNS + INDEX_COLUMNS + ['old_game_id']))
    for game_id, df in load_season(request.param, DATA_DIR, columns).groupby('old_game_id'):
        df = df.sort_values('play_id').reset_index(drop=True).copy()
        add_time_column(df)
        add_yards_column(df)
        df = in_game_order(df)
        games[game_id] = df, game_data(df, teams)
    return games


def test_final_scores(games):
    for game_id, (df, game) in games.items():
        real = {df.home_team.iloc[0]: df.home_score.iloc[0], df.away_team.iloc[0]: df.away_score.iloc[0]}
        assert game['final_score'] == real, game_id


def test_labels_apart(games):
    """Two scores by one team need at least a kickoff between them, so labels on
    the same side closer than two plays mean a score was counted twice"""
    for game_id, (df, game) in games.items():
        for team in (game['home'], game['away']):
            plays = [label['play'] for label in game['labels'] if label['team'] == team]
            assert all(b - a >= 2 for a, b in zip(plays, plays[1:])), (game_id, team, plays)


def test_clock_stops(games):
    """Every play has a known stop, and a duration that is never negative; only a
    few, out of order in the data, have none"""
    stops = {'quarter_end', 'two_minute_warning', 'timeout', 'score', 'turnover', 'kick',
             'incomplete', 'penalty', 'out_of_bounds', 'running'}
    plays = [play for df, game in games.values() for play in game['plays']]
    assert {play['stop'] for play in plays} == stops
    assert all(play['duration'] is None or play['duration'] >= 0 for play in plays)
    assert sum(play['duration'] is None for play in plays) < len(plays) / 500


def test_json(games):
    """Every game is strict JSON, with no NaN, as build writes it"""
    for game_id, (df, game) in games.items():
        json.dumps(game, allow_nan=False)


def test_win_probability(games):
    """Nearly every play has the home team's chance of winning: drop_win_spikes
    takes out about one a game in 1999 and 2000, and next to none after"""
    chances = [play['home_wp'] for df, game in games.values() for play in game['plays']]
    assert all(0 <= chance <= 1 for chance in chances if chance is not None)
    assert sum(chance is None for chance in chances) < len(chances) / 100


def test_turnovers(games):
    """Every interception and lost fumble that says where has its spot, on the field, and
    play numbers are each used once, with none skipped"""
    for game_id, (df, game) in games.items():
        marks = [play['turnover'] for play in game['plays'] if play['turnover']]
        # the plays game_data draws, a scoring play with no play_type included
        play = df.posteam.notna() & df.quarter_seconds_remaining.notna() & (
            df.play_type.notna() | (df.touchdown == 1) | (df.safety == 1))
        real = df[((df.interception == 1) | (df.fumble_lost == 1)) & (df.play_type != 'no_play')
                  & play & df.two_point_conv_result.isna()
                  # a few say only that the play is under review
                  & df.desc.str.contains('INTERCEPTED by|RECOVERED by|End Zone, Touchback')]
        assert len(marks) == len(real), game_id
        assert all(-10 <= mark['y'] <= 110 for mark in marks), game_id
        assert {mark['team'] for mark in marks} <= {game['home'], game['away']}, game_id
        numbers = sorted([play['play'] for play in game['plays']] + [mark['play'] for mark in marks])
        assert numbers == list(range(1, len(numbers) + 1)), game_id
