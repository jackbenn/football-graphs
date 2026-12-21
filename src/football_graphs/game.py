"""Turning a game's play-by-play into what a plot of it shows."""

import re

import pandas as pd

from .colors import pick_colors

# the play-by-play columns game_data reads, before add_time_column and
# add_yards_column add theirs
COLUMNS = ['game_id', 'home_team', 'away_team', 'game_date', 'qtr', 'quarter_seconds_remaining',
           'play_type', 'posteam', 'defteam', 'yardline_100', 'down', 'touchdown', 'td_team',
           'field_goal_result', 'extra_point_result', 'two_point_conv_result', 'safety',
           'posteam_score', 'posteam_score_post', 'defensive_two_point_conv', 'ydstogo', 'desc',
           'timeout', 'timeout_team', 'incomplete_pass', 'out_of_bounds', 'penalty', 'interception',
           'fumble_lost', 'fourth_down_failed', 'kickoff_attempt', 'sack', 'home_wp']


def late(quarter, clock):
    """Whether the clock stops for good when a play goes out of bounds: in the
    last two minutes of the first half, or the last five of the second half or
    of overtime. Earlier, it restarts when the ball is ready for play, so the
    clock is taken as running."""
    return clock <= (120 if quarter == 2 else 300 if quarter >= 4 else -1)


def clock_stop(row):
    """What stopped the clock after a play, as far as the play's own columns tell:
    the first that applies of a score (or a try after a touchdown), a turnover, a
    kick, an incomplete pass, a penalty (such as one that cancels an incomplete
    pass, or an offside before the snap), and going out of bounds late in a half;
    else 'running'. add_clock_stops puts a timeout, the two-minute warning and
    the end of a quarter ahead of these."""
    if (row.touchdown == 1 or row.field_goal_result == 'made' or row.safety == 1
            or row.play_type == 'extra_point' or pd.notna(row.two_point_conv_result)):
        return 'score'
    if row.interception == 1 or row.fumble_lost == 1 or row.fourth_down_failed == 1:
        return 'turnover'
    if row.play_type in ('kickoff', 'punt', 'field_goal'):
        return 'kick'
    if row.incomplete_pass == 1:    # spikes too
        return 'incomplete'
    if row.penalty == 1 or row.play_type == 'no_play':    # offsetting penalties have no `penalty`
        return 'penalty'
    if row.out_of_bounds == 1 and late(row.qtr, row.quarter_seconds_remaining):
        return 'out_of_bounds'
    return 'running'


SPOT = r'(?:(?P<side>[A-Z]{2,3}) (?P<yards>-?\d+)|50)\b'
INTERCEPTED = re.compile(r'INTERCEPTED by .*? at ' + SPOT)
# in capitals only when the other team recovers; the player is sometimes left out
RECOVERED = re.compile(r'RECOVERED by (?P<team>[A-Z]{2,3})\b.*? at ' + SPOT)


def team_names(row):
    """The game's two teams under every name the description might use for them,
    to the name the team columns use: the columns call a team that has moved by
    its current name (LV), but older descriptions, and the game_id, keep the one
    it had (OAK)"""
    _, _, away, home = row.game_id.split('_')
    return {away: row.away_team, home: row.home_team,
            row.away_team: row.away_team, row.home_team: row.home_team}


def turnover(row):
    """Where an interception was caught or a lost fumble recovered, and the team
    that gained the ball, as {'y': ..., 'team': ...}, or None for any other play,
    a try included, or one whose description doesn't say (a few say only that the
    play is under review). Only the description has the spot: air_yards stops at
    the goal line, and yards_gained is sometimes to the fumble and sometimes to
    the recovery."""
    if (row.play_type in ('no_play', 'extra_point') or pd.notna(row.two_point_conv_result)
            or not (row.interception == 1 or row.fumble_lost == 1)):
        return None
    # after a reversal, the description starts over with what stood
    desc = row.desc.split('REVERSED')[-1]
    match = (INTERCEPTED if row.interception == 1 else RECOVERED).search(desc)
    if match is None:
        # fumbled out through the end zone: a touchback for the defense
        if 'ball out of bounds in End Zone, Touchback' in desc:
            return {'y': 100.0 if row.posteam == row.home_team else 0.0, 'team': row.defteam}
        return None
    names = team_names(row)
    y = 50 if match['side'] is None else int(match['yards'])    # negative in the end zone
    if names.get(match['side']) == row.away_team:
        y = 100 - y
    if row.interception == 1:
        return {'y': float(y), 'team': row.defteam}
    return {'y': float(y), 'team': names.get(match['team'], row.defteam)}


def guess_play_type(desc):
    """What kind of play a description is of, for the few scoring plays (1999 and
    2000) that the data gives no play_type"""
    for words, play_type in [('field goal', 'field_goal'), (' punts ', 'punt'),
                             (' kicks ', 'kickoff'), (' pass', 'pass'), (' sacked ', 'pass')]:
        if words in desc:
            return play_type
    return 'run'


def game_data(df, teams):
    """What a plot of the game shows, as plain data that can be saved as JSON:
    the teams, each play (where its marker goes, and its details: the clock, down
    and distance, description, the home team's chance of winning before it
    (`home_wp`, as in drop_win_spikes), the score after it, any timeouts called after it,
    and how many seconds of game clock it took and what stopped the clock, as in
    add_clock_stops), a line segment for each play, the score labels, and where
    each quarter starts. An interception or lost fumble takes two play numbers,
    its own and one for its `turnover`, where the ball changed hands, with a
    segment to there and another for the return. Every point has both an x for the play number (`play`)
    and one for the game clock in seconds (`time`), and a `y` from
    add_yards_column.

    The data leaves some plays out, and game_data makes up for what it can: a
    try with no touchdown before it, when the data's own score has one, scores
    the missing touchdown too, and a scoring play or try with no play_type is
    still a play. Pass the rows in_game_order."""
    untyped = (df.play_type.isna() & df.posteam.notna()
               & ((df.touchdown == 1) | (df.field_goal_result == 'made') | (df.safety == 1)
                  | df.extra_point_result.notna() | df.two_point_conv_result.notna()))
    if untyped.any():
        df = df.copy()
        df.loc[untyped, 'play_type'] = df.desc[untyped].map(guess_play_type)
        df.loc[untyped & df.extra_point_result.notna(), 'play_type'] = 'extra_point'
    home, away = df.home_team.iloc[0], df.away_team.iloc[0]
    home_color, away_color = pick_colors(teams, home, away)
    colors = {home: home_color, away: away_color}
    target = {home: 100, away: 0}    # the end zone each team drives toward
    scores = {home: 0, away: 0}
    segments, plays, labels = [], [], []
    play = 0
    quarter_starts = {}    # quarter -> play number of its first play
    last = None        # the point and color of the previous play, and its type
    last_end = None    # the end zone the previous play ended in, if it did
    touchdown = None   # the label of a touchdown whose try is still to come
    awaiting = set()   # teams with a touchdown whose try is still to come; rows can
                       # be out of order, so another play can come between them

    def score(team, points, conversion=False):
        scores[team] += points
        if conversion:    # update the label already at the touchdown
            next(label for label in reversed(labels) if label['team'] == team)['score'] = scores[team]
            return
        # a team can score twice within two plays, as with a kickoff returned for a
        # touchdown after its field goal; the labels would overlap, so keep the later
        before = next((label for label in reversed(labels) if label['team'] == team), None)
        if before is not None and point['play'] - before['play'] < 2:
            labels.remove(before)
        labels.append(dict(point, team=team, score=scores[team]))

    for i, row in df.iterrows():
        # not plays: timeouts, a few with no clock ('BLANK PLAY'), and a few notes
        # with no yard line ('One-yard difference on change of possession Timeout')
        is_play = (pd.notna(row.play_type) and pd.notna(row.posteam)
                   and pd.notna(row.quarter_seconds_remaining) and pd.notna(row.Position))
        # a timeout is its own row, or else on the play it follows, such as a lost challenge
        if row.timeout == 1 and plays and not is_play:
            plays[-1]['timeouts'].append(row.timeout_team)
        if not is_play:
            continue
        # posteam is the receiving team on kickoffs, even one called back by a
        # penalty (a no_play); this wants the kicking team
        kickoff = row.kickoff_attempt == 1
        if kickoff:
            offense, defense = row.defteam, row.posteam
        else:
            offense, defense = row.posteam, row.defteam
        play += 1
        quarter_starts.setdefault(int(row.qtr), play)
        point = {'play': play, 'time': float(row.Time)}
        color = colors[offense]
        # the data calls a sack a pass, but the ball isn't thrown
        play_type = 'sack' if row.sack == 1 and row.play_type == 'pass' else row.play_type

        # the line for the previous play: into the end zone it ended in, or else
        # to this play's spot, except that a kickoff starts a new possession
        if last is not None and (last_end is not None or not kickoff):
            end = float(row.Position) if last_end is None else last_end
            segments.append({'play': [last['play'], play], 'time': [last['time'], point['time']],
                             'y': [last['y'], end], 'play_type': last['play_type'],
                             'color': last['color']})

        if kickoff:
            kind = 'kickoff'
        elif row.down == 1:
            kind = 'first_down'
        else:
            kind = 'play'
        plays.append(dict(point, y=float(row.Position), kind=kind, color=color, offense=offense,
                          play_type=play_type, quarter=int(row.qtr),
                          clock=int(row.quarter_seconds_remaining),
                          down=None if pd.isna(row.down) else int(row.down),
                          distance=None if pd.isna(row.down) else int(row.ydstogo),
                          home_wp=None if pd.isna(row.home_wp) else round(float(row.home_wp), 3),
                          desc=row.desc, timeouts=[], stop=clock_stop(row), turnover=None))

        # a touchdown's label goes between it and its try; two-point tries are
        # recorded as passes or runs, and a penalty can come before the try
        if row.play_type == 'extra_point' or pd.notna(row.two_point_conv_result):
            # its touchdown is missing from the data, which still counted it
            if offense not in awaiting and scores[offense] + 6 <= row.posteam_score:
                score(offense, 6)
                labels[-1].update(play=play - 0.5, time=point['time'])
            elif touchdown is not None:
                touchdown['play'] = (touchdown['play'] + play) / 2
                touchdown['time'] = (touchdown['time'] + point['time']) / 2
            touchdown = None
            # a try called back by a penalty has no result, and is tried again
            if pd.notna(row.extra_point_result) or pd.notna(row.two_point_conv_result):
                awaiting.discard(offense)
        elif row.play_type != 'no_play':
            touchdown = None

        # scores, and the end zone the play ended in, if any
        last_end = None
        if row.touchdown == 1:
            # td_team, since the defense can score too (e.g. a fumble return)
            score(row.td_team, 6)
            touchdown = labels[-1]
            awaiting.add(row.td_team)
            last_end = target[row.td_team]
        if row.field_goal_result == 'made':
            score(offense, 3)
            last_end = target[offense]
        if row.play_type == 'extra_point':    # good or not, it's kicked at the goal
            last_end = target[offense]
        if row.extra_point_result == 'good':
            score(offense, 1, conversion=True)
        if row.two_point_conv_result == 'success':
            score(offense, 2, conversion=True)
            last_end = target[offense]
        # a safety usually scores for the defense, but for the kicking team when
        # the receiving team gives one up on a return; the score columns say which
        if row.safety == 1:
            scorer = row.posteam if row.posteam_score_post > row.posteam_score else row.defteam
            score(scorer, 2)
            last_end = target[scorer]
        if row.defensive_two_point_conv == 1:
            score(row.defteam, 2)
            last_end = target[row.defteam]

        plays[-1]['score'] = dict(scores)    # after the play, conversions included
        if row.timeout == 1:
            plays[-1]['timeouts'].append(row.timeout_team)
        last = dict(point, y=float(row.Position), play_type=play_type, color=color)

        # the line to a turnover, which then starts the line for the return
        change = turnover(row)
        if change is not None:
            play += 1
            plays[-1]['turnover'] = dict(change, play=play)
            segments.append({'play': [last['play'], play], 'time': [last['time']] * 2,
                             'y': [last['y'], change['y']], 'play_type': last['play_type'],
                             'color': color})
            last = dict(last, play=play, y=change['y'], play_type='run',
                        color=colors[change['team']])
            if touchdown is not None:
                touchdown['play'] = play

    add_clock_stops(plays, df.groupby('qtr').Time.max())
    drop_win_spikes(plays)

    date = pd.Timestamp(df.game_date.iloc[0])
    return {
        'home': home,
        'away': away,
        'teams': {team: {'name': teams.team_name[team], 'nick': teams.team_nick[team],
                         'color': colors[team]}
                  for team in (home, away)},
        'date': date.strftime('%Y-%m-%d'),
        'segments': segments,
        'plays': plays,
        'labels': labels,
        # quarters start between the last play of one and the first of the next
        'quarters': [{'quarter': q, 'play': 0 if q == 1 else first - 0.5, 'time': (q-1)*15*60}
                     for q, first in quarter_starts.items()],
        'final_score': scores,
    }


def drop_win_spikes(plays):
    """Set home_wp to None where it jumps more than 30 points for one play and
    straight back, as on about one kickoff a game in 1999 and 2000, where it is
    as low as 0 or as high as 1. A play is compared with the last chance kept
    before it, and the first play with the next only."""
    kept = None
    for play, after in zip(plays, plays[1:] + [None]):
        chance, after = play['home_wp'], after and after['home_wp']
        before = after if play is plays[0] else kept
        if None not in (chance, before, after) and (
                abs(chance - before) > 0.3 and abs(chance - after) > 0.3 and abs(before - after) < 0.15):
            play['home_wp'] = None
        elif chance is not None:
            kept = chance


def add_clock_stops(plays, period_ends):
    """Give each play its `duration`, the seconds of game clock from its snap to
    the next one, or to the end of its period (from period_ends, the game time
    at which each period ends) for the last play of one. Settle its `stop`, what
    stopped the clock after it: the end of the quarter, the two-minute warning, or
    a timeout, ahead of the reason clock_stop gave it.

    A play the clock runs backwards from has duration None. in_game_order puts
    nearly every row in place, but a few have a wrong clock."""
    for play, after in zip(plays, plays[1:] + [None]):
        if after is None or after['quarter'] > play['quarter']:
            play['duration'] = float(period_ends[play['quarter']]) - play['time']
            play['stop'] = 'quarter_end'
            continue
        duration = after['time'] - play['time']
        play['duration'] = duration if duration >= 0 else None
        if play['duration'] is None:
            continue
        if play['quarter'] in (2, 4, 5, 6) and play['clock'] > 120 >= after['clock']:
            play['stop'] = 'two_minute_warning'
        elif play['timeouts']:
            play['stop'] = 'timeout'
