"""Checks of every game of the 2018 season, using the downloaded data."""

import pytest

from football_graphs.data import add_time_column, add_yards_column, load_season
from football_graphs.game import game_data

from conftest import DATA_DIR

pytestmark = pytest.mark.slow


@pytest.fixture(scope='module')
def games(teams):
    """The 2018 games as {old_game_id: (rows, game_data)}"""
    if not (DATA_DIR / 'play_by_play_2018.csv.gz').exists():
        pytest.skip('no downloaded 2018 play-by-play in data/')
    games = {}
    for game_id, df in load_season(2018, DATA_DIR).groupby('old_game_id'):
        df = df.sort_values('play_id').reset_index(drop=True).copy()
        add_time_column(df)
        add_yards_column(df)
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


def test_win_probability(games):
    """Every play has the home team's chance of winning"""
    for game_id, (df, game) in games.items():
        assert all(0 <= play['home_wp'] <= 1 for play in game['plays']), game_id


def test_turnovers(games):
    """Every interception and lost fumble has its spot, on the field, and
    play numbers are each used once, with none skipped"""
    for game_id, (df, game) in games.items():
        marks = [play['turnover'] for play in game['plays'] if play['turnover']]
        real = df[((df.interception == 1) | (df.fumble_lost == 1)) & (df.play_type != 'no_play')
                  & df.play_type.notna() & df.two_point_conv_result.isna()]
        assert len(marks) == len(real), game_id
        assert all(-10 <= mark['y'] <= 110 for mark in marks), game_id
        assert {mark['team'] for mark in marks} <= {game['home'], game['away']}, game_id
        numbers = sorted([play['play'] for play in game['plays']] + [mark['play'] for mark in marks])
        assert numbers == list(range(1, len(numbers) + 1)), game_id
