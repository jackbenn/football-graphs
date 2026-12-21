"""Hand-built games for the scoring edge cases; these need no downloaded data."""

import json

import numpy as np
import pandas as pd

from football_graphs.data import add_time_column, add_yards_column, in_game_order
from football_graphs.game import game_data

HOME, AWAY = 'HOM', 'AWY'
TEAMS = pd.DataFrame({'team_name': ['Hometown Hosts', 'Away City Visitors'],
                      'team_nick': ['Hosts', 'Visitors'],
                      'team_color': ['#0b3d91', '#c8102e'],
                      'team_color2': np.nan, 'team_color3': np.nan, 'team_color4': np.nan},
                     index=pd.Index([HOME, AWAY], name='team_abbr'))
COLORS = {HOME: '#0b3d91', AWAY: '#c8102e'}


def other(team):
    return AWAY if team == HOME else HOME


def kickoff(kicking, yardline_100=35, **columns):
    """A kickoff from the kicking team's own 35; posteam is the receiving team"""
    return dict(play_type='kickoff', posteam=other(kicking), defteam=kicking,
                yardline_100=yardline_100, kickoff_attempt=1, **columns)


def snap(play_type, offense, yardline_100, down=1, **columns):
    return dict(play_type=play_type, posteam=offense, defteam=other(offense),
                yardline_100=yardline_100, down=down, **columns)


def game(*plays):
    """game_data for the plays given, each a dict of its columns that differ from
    a play that scores nothing, thirty seconds apart"""
    ordinary = dict(game_id='2018_01_AWY_HOM', home_team=HOME, away_team=AWAY,
                    game_date='2018-09-09', qtr=1, down=np.nan, ydstogo=10, touchdown=0,
                    td_team=np.nan, field_goal_result=np.nan, extra_point_result=np.nan,
                    two_point_conv_result=np.nan, safety=0, posteam_score=0,
                    posteam_score_post=0, defensive_two_point_conv=0, desc='a play',
                    timeout=0, timeout_team=np.nan, incomplete_pass=0, out_of_bounds=0,
                    penalty=0, interception=0, fumble_lost=0, fourth_down_failed=0,
                    kickoff_attempt=0, sack=0, home_wp=0.5)
    df = pd.DataFrame([{**ordinary, 'quarter_seconds_remaining': 900 - 30*i, **play}
                       for i, play in enumerate(plays)])
    add_time_column(df)
    add_yards_column(df)
    data = game_data(df, TEAMS)
    json.dumps(data, allow_nan=False)
    return data


def labels(data):
    return [(label['play'], label['team'], label['score']) for label in data['labels']]


def segment_from(data, play):
    return next(segment for segment in data['segments'] if segment['play'][0] == play)


def test_defensive_touchdown():
    """An interception returned for a touchdown scores for the defense, and the
    line runs, in the offense's color, into the end zone the defense attacks"""
    data = game(kickoff(HOME),
                snap('run', AWAY, 75),
                snap('pass', AWAY, 70, down=2, touchdown=1, td_team=HOME),
                snap('extra_point', HOME, 15, down=np.nan, extra_point_result='good'),
                kickoff(HOME))
    assert data['final_score'] == {HOME: 7, AWAY: 0}
    assert labels(data) == [(3.5, HOME, 7)]
    interception = segment_from(data, 3)
    assert interception['y'][1] == 100
    assert interception['color'] == COLORS[AWAY]
    assert segment_from(data, 4)['y'][1] == 100


def test_punt_return_safety():
    """A returner tackled in his own end zone gives the kicking team the safety;
    on a punt the kicking team is posteam"""
    data = game(kickoff(HOME),
                snap('run', AWAY, 75),
                snap('punt', AWAY, 80, down=4, safety=1, posteam_score=0, posteam_score_post=2),
                kickoff(HOME, yardline_100=20))    # the free kick after a safety
    assert data['final_score'] == {HOME: 0, AWAY: 2}
    assert labels(data) == [(3, AWAY, 2)]
    assert segment_from(data, 3)['y'][1] == 0


def test_safety_on_offense():
    """A ball carrier tackled in his own end zone gives the defense the safety"""
    data = game(kickoff(AWAY),
                snap('run', HOME, 95, safety=1, posteam_score=0, posteam_score_post=0),
                kickoff(HOME, yardline_100=20))
    assert data['final_score'] == {HOME: 0, AWAY: 2}
    assert labels(data) == [(2, AWAY, 2)]
    assert segment_from(data, 2)['y'][1] == 0


def test_defensive_two_point_return():
    """A two-point try returned by the defense scores it two, with its own label,
    and leaves the touchdown's label at six"""
    data = game(kickoff(HOME),
                snap('pass', AWAY, 10, touchdown=1, td_team=AWAY),
                snap('pass', AWAY, 2, down=np.nan, two_point_conv_result='failure',
                     defensive_two_point_conv=1),
                kickoff(AWAY))
    assert data['final_score'] == {HOME: 2, AWAY: 6}
    assert labels(data) == [(2.5, AWAY, 6), (3, HOME, 2)]
    assert segment_from(data, 3)['y'][1] == 100


def test_first_play_not_a_kickoff():
    """As in 2018102500: the opening kickoff is called back by a penalty, so the
    first play is a no_play, with the receiving team as posteam; it is still a
    kickoff by the kicking team, and the kickoff after it starts a new line"""
    data = game(dict(kickoff(HOME), play_type='no_play', penalty=1),
                kickoff(HOME, yardline_100=40),
                snap('pass', AWAY, 75))
    assert [play['play'] for play in data['plays']] == [1, 2, 3]
    assert [play['kind'] for play in data['plays']] == ['kickoff', 'kickoff', 'first_down']
    assert data['plays'][0]['offense'] == HOME and data['plays'][0]['color'] == COLORS[HOME]
    assert [segment['play'] for segment in data['segments']] == [[2, 3]]
    assert data['quarters'] == [{'quarter': 1, 'play': 0, 'time': 0}]
    assert data['final_score'] == {HOME: 0, AWAY: 0}


def test_plays():
    """Each play's details, and the score after it: a touchdown is 6, and the
    extra point makes it 7 on the next play"""
    data = game(kickoff(HOME),
                snap('pass', AWAY, 10, desc='a touchdown pass', touchdown=1, td_team=AWAY),
                snap('extra_point', AWAY, 15, down=np.nan, extra_point_result='good'))
    touchdown = data['plays'][1]
    assert touchdown['offense'] == AWAY and touchdown['play_type'] == 'pass'
    assert (touchdown['quarter'], touchdown['clock']) == (1, 870)
    assert (touchdown['down'], touchdown['distance']) == (1, 10)
    assert touchdown['desc'] == 'a touchdown pass'
    assert [play['score'] for play in data['plays']] == [{HOME: 0, AWAY: 0}, {HOME: 0, AWAY: 6},
                                                        {HOME: 0, AWAY: 7}]
    assert data['plays'][0]['down'] is None and data['plays'][0]['distance'] is None


def test_timeouts():
    """A timeout goes with the play before it, whether it is its own row or is
    recorded on that play, as a lost challenge is"""
    timeout = dict(play_type='no_play', posteam=np.nan, defteam=np.nan, yardline_100=np.nan,
                   timeout=1, timeout_team=HOME)
    data = game(kickoff(HOME),
                snap('run', AWAY, 75),
                timeout,
                snap('pass', AWAY, 70, down=2, timeout=1, timeout_team=HOME))
    assert [play['timeouts'] for play in data['plays']] == [[], [HOME], [HOME]]


def test_overtime_clock():
    """Regular-season overtime is 10 minutes, playoff overtime 15; either way the
    game clock carries on from the end of the fourth quarter"""
    for length in (600, 900):
        data = game(kickoff(HOME, qtr=4, quarter_seconds_remaining=10),
                    kickoff(AWAY, qtr=5, quarter_seconds_remaining=length),
                    snap('run', HOME, 75, qtr=5, quarter_seconds_remaining=length - 5))
        assert [play['time'] for play in data['plays']] == [3590, 3600, 3605]


def stops(data):
    return [(play['duration'], play['stop']) for play in data['plays']]


def test_clock_stops():
    """Each play's duration runs to the next snap, and its stop is what the play
    did to the clock; the last play of a quarter runs to its end"""
    timeout = dict(play_type='no_play', posteam=np.nan, defteam=np.nan, yardline_100=np.nan,
                   timeout=1, timeout_team=HOME)
    data = game(kickoff(HOME),
                snap('run', AWAY, 75),
                snap('pass', AWAY, 75, down=2, incomplete_pass=1),
                snap('no_play', AWAY, 75, down=3, penalty=1),
                snap('run', AWAY, 70, down=3, out_of_bounds=1),    # early: the clock restarts
                snap('pass', AWAY, 60, interception=1),
                snap('run', HOME, 40),
                timeout,
                snap('pass', HOME, 35, down=2, touchdown=1, td_team=HOME),
                snap('extra_point', HOME, 15, down=np.nan, extra_point_result='good'),
                kickoff(AWAY, quarter_seconds_remaining=300),
                snap('run', HOME, 75, quarter_seconds_remaining=290),
                dict(play_type=np.nan, posteam=np.nan, defteam=np.nan, yardline_100=np.nan,
                     desc='END QUARTER 1', quarter_seconds_remaining=0))
    assert stops(data) == [(30, 'kick'), (30, 'running'), (30, 'incomplete'), (30, 'penalty'),
                           (30, 'running'), (30, 'turnover'), (60, 'timeout'), (30, 'score'),
                           (330, 'score'), (10, 'kick'), (290, 'quarter_end')]


def test_clock_stops_late():
    """The two-minute warning, and going out of bounds late in a half"""
    end_of_half = dict(play_type=np.nan, posteam=np.nan, defteam=np.nan, yardline_100=np.nan,
                       desc='END QUARTER 2', qtr=2, quarter_seconds_remaining=0)
    data = game(snap('run', AWAY, 75, qtr=2, quarter_seconds_remaining=150),
                snap('run', AWAY, 70, qtr=2, quarter_seconds_remaining=120, out_of_bounds=1),
                snap('run', AWAY, 60, qtr=2, quarter_seconds_remaining=115),
                end_of_half,
                snap('run', AWAY, 60, qtr=4, quarter_seconds_remaining=310, out_of_bounds=1),
                snap('run', AWAY, 50, qtr=4, quarter_seconds_remaining=280, out_of_bounds=1),
                snap('run', AWAY, 40, qtr=4, quarter_seconds_remaining=275))
    assert stops(data) == [(30, 'two_minute_warning'), (5, 'out_of_bounds'), (115, 'quarter_end'),
                           (30, 'running'), (5, 'out_of_bounds'), (0, 'quarter_end')]


def test_clock_runs_backwards():
    """A play out of order in the data, here one from the quarter before, leaves
    the play before it with no duration, and doesn't end that play's quarter"""
    data = game(snap('run', AWAY, 75, qtr=2, quarter_seconds_remaining=400),
                snap('run', AWAY, 70, qtr=1, quarter_seconds_remaining=10),
                snap('run', AWAY, 65, qtr=2, quarter_seconds_remaining=370))
    assert stops(data)[0] == (None, 'running')


def test_interception():
    """An interception gets a play number of its own, at the spot of the catch, with
    the throw in the offense's color and the return in the other team's"""
    data = game(kickoff(HOME),
                snap('pass', AWAY, 70, interception=1,    # at y 70
                     desc='pass INTERCEPTED by 1-A.Bee at HOM 40. 1-A.Bee to AWY 45 for 15 yards.'),
                snap('run', HOME, 45))
    assert [play['play'] for play in data['plays']] == [1, 2, 4]
    assert data['plays'][1]['turnover'] == {'play': 3, 'y': 40, 'team': HOME}
    assert data['plays'][0]['turnover'] is None
    throw, back = segment_from(data, 2), segment_from(data, 3)
    assert (throw['play'], throw['y'], throw['color']) == ([2, 3], [70, 40], COLORS[AWAY])
    assert (back['play'], back['y'], back['color']) == ([3, 4], [40, 55], COLORS[HOME])
    assert (throw['play_type'], back['play_type']) == ('pass', 'run')


def test_interception_touchdown():
    """The return runs to the goal line, with the label between it and the try"""
    data = game(snap('pass', AWAY, 70, interception=1, touchdown=1, td_team=HOME,
                     desc='pass INTERCEPTED by 1-A.Bee at 50. 1-A.Bee for 50 yards, TOUCHDOWN.'),
                snap('extra_point', HOME, 15, down=np.nan, extra_point_result='good'))
    assert segment_from(data, 2)['y'] == [50, 100]
    assert labels(data) == [(2.5, HOME, 7)]


def test_turnover_spots():
    """The spot comes from what stood after a review, can be in the end zone, and is
    the recovery's for a fumble, or the goal line for one out through the end zone;
    a muffed punt goes to the kicking team, and a try has no turnover"""
    intercepted = 'pass INTERCEPTED by 1-A.Bee at {}. Touchback.'
    fumble = '1-A.Bee to AWY 40 for 2 yards. FUMBLES, RECOVERED by HOM-2-C.Dee at AWY 37.'
    data = game(snap('pass', AWAY, 70, interception=1, desc=intercepted.format('HOM -9')),
                snap('pass', HOME, 70, interception=1, desc=intercepted.format('AWY -9')),
                snap('run', AWAY, 62, fumble_lost=1, desc=fumble),
                snap('pass', AWAY, 62, interception=1,
                     desc=intercepted.format('HOM 30') + ' The play was REVERSED. '
                          + intercepted.format('HOM 35')),
                snap('punt', HOME, 60, down=4, fumble_lost=1,
                     desc='punts. MUFFS catch, RECOVERED by HOM-3-E.Eff at AWY 12.'),
                snap('run', AWAY, 5, fumble_lost=1,
                     desc='FUMBLES, ball out of bounds in End Zone, Touchback.'),
                snap('pass', HOME, 2, down=np.nan, two_point_conv_result='failure',
                     interception=1, desc=intercepted.format('AWY -2')))
    assert [play['turnover'] and (play['turnover']['y'], play['turnover']['team'])
            for play in data['plays']] == [(-9, HOME), (109, AWAY), (63, HOME), (35, HOME),
                                           (88, HOME), (0, HOME), None]


def test_sack():
    """A sack, a pass in the data, is its own play type, on the play and its line"""
    data = game(snap('pass', AWAY, 70, sack=1),
                snap('pass', AWAY, 79, down=2),
                snap('run', AWAY, 70, down=3))
    assert [play['play_type'] for play in data['plays']] == ['sack', 'pass', 'run']
    assert [segment['play_type'] for segment in data['segments']] == ['sack', 'pass']


def test_win_probability():
    """The home team's chance before each play, whoever has the ball, or None"""
    data = game(snap('run', AWAY, 70, home_wp=0.61249), snap('run', HOME, 70, home_wp=np.nan))
    assert [play['home_wp'] for play in data['plays']] == [0.612, None]


def test_moved_team():
    """A team that has moved is called by its old name in the description and the
    game_id (OAK), but by its new one in the team columns (here HOM)"""
    data = game(snap('pass', AWAY, 70, interception=1, game_id='1999_01_AWY_OAK',
                     desc='pass INTERCEPTED by 1-A.Bee at OAK 40. Touchback.'),
                snap('run', HOME, 70, fumble_lost=1, game_id='1999_01_AWY_OAK',
                     desc='FUMBLES, RECOVERED by AWY at OAK 20.'))
    assert [(p['turnover']['y'], p['turnover']['team']) for p in data['plays']] == [(40, HOME),
                                                                                  (20, AWAY)]


def test_missing_touchdown():
    """A try with no touchdown before it, as when the data leaves the touchdown out
    but its score (posteam_score) counts it, scores the touchdown too, labeled
    just before the try"""
    data = game(kickoff(HOME),
                snap('run', AWAY, 3),
                snap('extra_point', AWAY, 15, down=np.nan, extra_point_result='good',
                     posteam_score=6),
                kickoff(AWAY))
    assert data['final_score'] == {HOME: 0, AWAY: 7}
    assert labels(data) == [(2.5, AWAY, 7)]


def test_untyped_try():
    """An extra point with no play_type (some in 1999 and 2000) still counts"""
    data = game(snap('pass', AWAY, 10, touchdown=1, td_team=AWAY),
                snap(np.nan, AWAY, 15, extra_point_result='good', desc='1-A.Bee extra point is GOOD.'))
    assert data['final_score'] == {HOME: 0, AWAY: 7}


def test_in_game_order():
    """Rows go by the clock, then by play_id, with a row with no clock after the one
    before it"""
    df = pd.DataFrame({'game_id': 'g', 'play_id': [1, 2, 3, 4, 5], 'qtr': [1, 4, 1, 1, 1],
                       'quarter_seconds_remaining': [900, 100, 800, np.nan, 800]})
    add_time_column(df)
    assert in_game_order(df).play_id.tolist() == [1, 3, 4, 5, 2]


def test_win_spikes():
    """A chance that jumps for one play and straight back is dropped, the first
    play's against the next play only; a lasting jump stays"""
    data = game(kickoff(HOME, home_wp=0.0003), snap('run', AWAY, 75, home_wp=0.54),
                snap('run', AWAY, 70, down=2, home_wp=0.99), snap('run', AWAY, 65, down=3, home_wp=0.55),
                snap('run', AWAY, 60, home_wp=0.95), snap('run', AWAY, 55, down=2, home_wp=0.96))
    assert [play['home_wp'] for play in data['plays']] == [None, 0.54, None, 0.55, 0.95, 0.96]


def test_no_yard_line():
    """A note with no yard line is not a play, but its timeout counts"""
    data = game(snap('run', AWAY, 75), snap('no_play', AWAY, np.nan, down=np.nan, timeout=1,
                                            timeout_team=AWAY, desc='One-yard difference ... Timeout #1'),
                snap('run', AWAY, 70, down=2))
    assert len(data['plays']) == 2
    assert data['plays'][0]['timeouts'] == [AWAY]


def test_try_again():
    """A try called back by a penalty, so with no result, and tried again, is no
    sign of a missing touchdown"""
    data = game(kickoff(HOME),
                snap('pass', AWAY, 10, touchdown=1, td_team=AWAY),
                snap('extra_point', AWAY, 15, down=np.nan, penalty=1),
                snap('extra_point', AWAY, 15, down=np.nan, extra_point_result='good'))
    assert data['final_score'] == {HOME: 0, AWAY: 7}


def test_untyped_score():
    """A scoring play with no play_type (some in 1999 and 2000) is still a play,
    of the type its description says"""
    data = game(kickoff(HOME),
                snap(np.nan, AWAY, 30, touchdown=1, td_team=AWAY,
                     desc='1-A.Bee pass to 2-C.Dee for 30 yards, TOUCHDOWN.'),
                snap('extra_point', AWAY, 15, down=np.nan, extra_point_result='good'))
    assert [play['play_type'] for play in data['plays']] == ['kickoff', 'pass', 'extra_point']
    assert data['final_score'] == {HOME: 0, AWAY: 7}


def test_close_scores():
    """Two scores by a team within two plays, a field goal and then the kickoff
    returned for a touchdown, leave only the later label, so they don't overlap"""
    data = game(snap('field_goal', HOME, 20, down=4, field_goal_result='made'),
                kickoff(AWAY, touchdown=1, td_team=HOME),
                snap('extra_point', HOME, 15, down=np.nan, extra_point_result='good'))
    assert data['final_score'] == {HOME: 10, AWAY: 0}
    assert labels(data) == [(2.5, HOME, 10)]


def test_no_clock():
    """A row with no clock ('BLANK PLAY') isn't a play"""
    data = game(snap('run', AWAY, 75),
                snap('no_play', AWAY, 75, down=2, desc='BLANK PLAY', quarter_seconds_remaining=np.nan),
                snap('run', AWAY, 70, down=2))
    assert len(data['plays']) == 2


def test_touchdown_label():
    """A touchdown's label goes between it and its try, even with a penalty
    between them, and stays at the touchdown when there is no try"""
    data = game(kickoff(HOME),
                snap('pass', AWAY, 10, touchdown=1, td_team=AWAY),
                snap('no_play', AWAY, 15, down=np.nan, penalty=1),
                snap('extra_point', AWAY, 20, down=np.nan, extra_point_result='failed'),
                kickoff(AWAY),
                snap('run', HOME, 5, touchdown=1, td_team=HOME))    # an overtime walk-off
    assert labels(data) == [(3, AWAY, 6), (6, HOME, 6)]
