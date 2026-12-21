// Drawing a game from its game_data JSON with D3: the port of draw_game in
// src/football_graphs/plot.py, by play number, with above it each team's score
// and the home team's chance of winning, and below it each play's down, in the offense's color, over a bar hanging down
// for the clock time it took, with a symbol between them for what stopped the
// clock.

const WIDTH = 1250, HEIGHT = 728;
const MARGIN = {right: 34, left: 52};    // and web/style.css indents to MARGIN.left
// the panels, top to bottom, in pixels, with the play details and the game
// graph's legend between the second and third, and the downs and the clock's
// marks between the last two
const SCORE = {top: 44, bottom: 114};
const WIN = {top: 128, bottom: 208};
const GAME = {top: 256, bottom: 584};
const DOWNS = 600;
const MARKS = 615;
const CLOCK = {top: 624, bottom: 704, most: 60};    // and the clock panel's bottom in seconds
// for the about page, which marks things on a drawn game
export const LAYOUT = {WIDTH, HEIGHT, SCORE, WIN, GAME, DOWNS, MARKS, CLOCK};

// dash pattern for the play that starts at each point, as in plot.py's STYLES
const SOLID = null, DOTTED = '1.5 2.5', DASHED = '6 3', DASHDOT = '8 3 1.5 3';
const STYLES = {run: SOLID, sack: SOLID, qb_kneel: SOLID, pass: DOTTED, qb_spike: DOTTED,
                kickoff: DASHED, punt: DASHED, field_goal: DASHED, extra_point: DASHED,
                no_play: DASHDOT};

// the markers for plays, and the game graph's legend: the markers, then the line styles
const SYMBOLS = {kickoff: d3.symbol(d3.symbolStar, 110),
                 first_down: d3.symbol(d3.symbolCircle, 36),
                 play: d3.symbol(d3.symbolCircle, 6),
                 turnover: d3.symbol(d3.symbolX, 46)};
const TURNOVER = {width: 2.8};    // the X's stroke
const LEGEND = [{label: 'kickoff', symbol: SYMBOLS.kickoff},
                {label: '1st down', symbol: SYMBOLS.first_down},
                {label: 'turnover', symbol: SYMBOLS.turnover, stroke: TURNOVER.width},
                {label: 'run', dash: SOLID}, {label: 'pass', dash: DOTTED},
                {label: 'kick', dash: DASHED}, {label: 'penalty', dash: DASHDOT},
                {label: 'line to gain', gain: true}];
const GAIN = {opacity: 0.35, width: 2};    // the line to gain, faint in the offense's color

// what stopped the clock after each play, as the legend shows it: game_data's
// reasons, each with a symbol drawn under the play's down, but the kicks and
// turnovers together as changes of possession. The clock running, a change of
// possession and the end of a quarter have no symbol: the first is the usual
// case, and the game graph already shows the other two.
// A timeout's triangle is in the color of the team that called it.
const MARK = '#55534e';    // the symbols' color, but for a timeout's
const STOPS = [
  {label: 'timeout', stops: ['timeout'],
   symbol: d3.symbol(d3.symbolTriangle, 30), rotate: 180, fill: MARK},
  {label: 'incomplete pass', stops: ['incomplete'],
   symbol: d3.symbol(d3.symbolX, 28), stroke: MARK},
  {label: 'out of bounds', stops: ['out_of_bounds'],
   symbol: d3.symbol(d3.symbolTriangle2, 26), rotate: 90, stroke: MARK},
  {label: 'penalty', stops: ['penalty'],
   symbol: d3.symbol(d3.symbolSquare, 26), fill: '#eda100'},
  {label: 'score', stops: ['score'],
   symbol: d3.symbol(d3.symbolDiamond, 34), fill: '#199e70'},
  {label: 'two-minute warning', stops: ['two_minute_warning'], bar: '#e87ba4'},
  {label: 'end of quarter', stops: ['quarter_end']},
  {label: 'change of possession', stops: ['kick', 'turnover']},
  {label: 'clock kept running', stops: ['running']},
];
const STOP = Object.fromEntries(STOPS.flatMap(item => item.stops.map(stop => [stop, item])));
const BAR = '#9d9b95';    // the clock bars

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
                'August', 'September', 'October', 'November', 'December'];

// Returns the game graph's scales, {x, y}: x from play number, y from add_yards_column's
// yards, to pixels in the viewBox.
export function drawGame(svg, game) {
  const {home, away, teams} = game;
  const target = {[home]: 100, [away]: 0};    // the end zone each team drives toward
  // an interception or lost fumble takes two columns, the second for where the
  // ball changed hands
  const turnovers = game.plays.filter(p => p.turnover).map(p => p.turnover);
  const last = game.plays.at(-1);
  // a play's room either side of the first and last, so their markers clear the frame
  const x = d3.scaleLinear([-1, (last.turnover ?? last).play + 2], [MARGIN.left, WIDTH - MARGIN.right]);
  const y = d3.scaleLinear([-10, 110], [GAME.bottom, GAME.top]);

  svg = d3.select(svg);
  svg.selectAll('*').remove();
  svg.attr('viewBox', `0 0 ${WIDTH} ${HEIGHT}`).attr('class', 'game');

  // yard lines, darker at the goal lines and midfield, and quarter lines, which
  // stop at the goal lines to leave the end zones to the score labels
  svg.append('g').selectAll('line')
    .data(d3.range(0, 101, 10))
    .join('line')
    .attr('x1', x.range()[0]).attr('x2', x.range()[1])
    .attr('y1', y).attr('y2', y)
    .attr('stroke', d => d % 50 === 0 ? '#999' : '#ddd').attr('shape-rendering', 'crispEdges');
  // quarters start between the last play of one and the first of the next
  svg.append('g').selectAll('line')
    .data(game.quarters.filter(q => q.quarter > 1))
    .join('line')
    .attr('x1', q => x(q.play)).attr('x2', q => x(q.play))
    .attr('y1', y(0)).attr('y2', y(100))
    .attr('stroke', 'black').attr('stroke-width', q => q.quarter === 3 ? 1.5 : 1);

  drawLineToGain(svg, game, x, y, target);
  svg.append('g').selectAll('line')
    .data(game.segments)
    .join('line')
    .attr('x1', s => x(s.play[0])).attr('x2', s => x(s.play[1]))
    .attr('y1', s => y(s.y[0])).attr('y2', s => y(s.y[1]))
    .attr('stroke', s => s.color).attr('stroke-width', 1)
    .attr('stroke-dasharray', s => STYLES[s.play_type] ?? SOLID);

  svg.append('g').selectAll('path')
    .data(game.plays)
    .join('path')
    .attr('d', p => SYMBOLS[p.kind]())
    .attr('transform', p => `translate(${x(p.play)},${y(p.y)})`)
    .attr('fill', p => p.color);
  // an X where the ball changed hands, in the color of the team that gained it
  svg.append('g').selectAll('path')
    .data(turnovers)
    .join('path')
    .attr('d', SYMBOLS.turnover())
    .attr('transform', t => `translate(${x(t.play)},${y(t.y)})`)
    .attr('fill', 'none').attr('stroke', t => teams[t.team].color)
    .attr('stroke-width', TURNOVER.width);

  // a score's label moves right of a turnover in the same end zone, if it would cover it
  const labelX = l => {
    const covered = turnovers.find(t => Math.abs(t.play - l.play) < 3 &&
                                        (target[l.team] === 100 ? t.y > 100 : t.y < 0));
    return covered ? x(covered.play) + 16 : x(l.play);
  };
  svg.append('g').selectAll('text')
    .data(game.labels)
    .join('text')
    // the same distance into either end zone
    .attr('x', labelX).attr('y', l => target[l.team] === 100 ? y(100) - 9 : y(0) + 9)
    .attr('fill', l => teams[l.team].color).attr('class', 'score')
    .attr('text-anchor', 'middle').attr('dominant-baseline', 'central')
    .text(l => l.score);

  // each team's name in the end zone it defends
  svg.append('g').selectAll('text')
    .data([[home, -5], [away, 105]])
    .join('text')
    .attr('x', x.range()[0] + 5).attr('y', ([, yards]) => y(yards))
    .attr('dominant-baseline', 'central')
    .attr('fill', ([team]) => teams[team].color).attr('class', 'team')
    .text(([team]) => teams[team].nick);

  // yards up both sides, with no ticks at the backs of the end zones; the
  // quarters are along the bottom of the clock panel
  bothSides(svg, x, axis => axis(y)
    .tickSizeOuter(0)
    .tickValues(d3.range(0, 101, 10))
    .tickFormat(d => 50 - Math.abs(d - 50)));
  axisTitle(svg, x, GAME, 'ball position');
  svg.append('rect')
    .attr('x', x.range()[0]).attr('y', y.range()[1])
    .attr('width', x.range()[1] - x.range()[0]).attr('height', y.range()[0] - y.range()[1])
    .attr('fill', 'none').attr('stroke', 'black').attr('stroke-width', 0.8);

  const [year, month, day] = game.date.split('-').map(Number);
  svg.append('text')
    .attr('x', (x.range()[0] + x.range()[1]) / 2).attr('y', 23)
    .attr('text-anchor', 'middle').attr('class', 'title')
    .text(`${teams[away].name} at ${teams[home].name}, ${MONTHS[month - 1]} ${day}, ${year}`);

  const legend = svg.append('g')
    .attr('transform', `translate(${x.range()[1]},${GAME.top - 12})`)
    .selectAll('g')
    .data(LEGEND.slice().reverse())
    .join('g');
  let right = 0;
  legend.each(function ({label, symbol, stroke, dash, gain}) {
    const item = d3.select(this);
    const text = item.append('text').attr('class', 'legend').attr('text-anchor', 'end')
      .attr('dominant-baseline', 'central').attr('x', right).text(label);
    const width = text.node().getComputedTextLength();
    if (symbol) {
      item.append('path').attr('d', symbol())
        .attr('stroke', stroke ? 'black' : 'none').attr('stroke-width', stroke)
        .attr('transform', `translate(${right - width - 14},0)`);
      right -= width + 38;
    } else {
      item.append('line')
        .attr('x1', right - width - 30).attr('x2', right - width - 6)
        .attr('stroke', 'black').attr('stroke-width', gain ? GAIN.width : 1)
        .attr('stroke-opacity', gain ? GAIN.opacity : 1).attr('stroke-dasharray', dash);
      right -= width + 46;
    }
  });

  const markScore = drawScore(svg, game, x);
  drawClock(svg, game, x);
  const markWin = drawWinProbability(svg, game, x);
  drawDetails(svg, game, x, x.range()[1] + right, play => { markScore(play); markWin(play); });
  return {x, y};
}

// each play's description, in a box left of the legend, for the play under the
// mouse anywhere from the top of the score to the bottom of the clock bars; a
// click pins it until the next click or Escape, and the arrow keys step a pinned
// play back and forth. The play's column is shaded behind everything, or both its
// columns if it was a turnover, and mark marks it in the score and the win
// probability.
function drawDetails(svg, game, x, legendLeft, mark) {
  const plays = game.plays;
  const width = x(1) - x(0);
  const column = svg.insert('rect', ':first-child').attr('class', 'column')
    .attr('y', SCORE.top).attr('height', CLOCK.bottom - SCORE.top)
    .style('display', 'none');
  const box = svg.append('foreignObject')
    .attr('x', x.range()[0]).attr('y', WIN.bottom + 6)
    .attr('width', legendLeft - 24 - x.range()[0]).attr('height', GAME.top - WIN.bottom - 10)
    .append('xhtml:div').attr('class', 'details');
  let pinned = null;    // the index in plays of the pinned play, if any

  const show = (i, isPinned = false) => {
    mark(i === null ? null : plays[i]);
    if (i === null) {
      column.style('display', 'none');
      box.classed('pinned', false).classed('hint', true).attr('title', null)
        .text('Point at a play for its description; click to keep it.');
      return;
    }
    column.style('display', null).classed('pinned', isPinned)
      .attr('x', x(plays[i].play) - width / 2)
      .attr('width', plays[i].turnover ? 2 * width : width);
    // the few too long for two lines are cut off, but whole in the tooltip
    box.classed('pinned', isPinned).classed('hint', false)
      .attr('title', plays[i].desc).text(plays[i].desc);
  };
  const under = event => {
    const [px, py] = d3.pointer(event, svg.node());
    if (py < SCORE.top || py > CLOCK.bottom || px < x.range()[0] || px > x.range()[1]) return null;
    // the last play to start at or before the column, which might be its turnover
    const column = Math.round(x.invert(px));
    return Math.max(0, d3.bisector(p => p.play).right(plays, column) - 1);
  };

  svg.on('pointermove', event => { if (pinned === null) show(under(event)); })
    .on('pointerleave', () => { if (pinned === null) show(null); })
    .on('click', event => {
      pinned = pinned === null ? under(event) : null;
      pinned === null ? show(under(event)) : show(pinned, true);
    });
  // namespaced, so drawing the next game replaces these rather than adding to them
  d3.select(window).on('keydown.details', event => {
    if (pinned === null || event.target.closest?.('input, button, summary')) return;
    if (event.key === 'Escape') pinned = null;
    else if (event.key === 'ArrowLeft') pinned = Math.max(0, pinned - 1);
    else if (event.key === 'ArrowRight') pinned = Math.min(plays.length - 1, pinned + 1);
    else return;
    event.preventDefault();
    show(pinned, pinned !== null);
  });
  show(null);
}

// the line to gain for each series of downs: a faint line in the offense's
// color from just before the first down, where the previous play's line would
// end, to just past the series' last play. Each play's
// own line is its ball position plus its distance, toward the goal the offense
// drives at, so a penalty that keeps the line keeps it here too, and goal to
// go puts it at the goal line. Consecutive plays by one offense with the same
// line are one series; a kick, a try or a change of possession ends it.
function drawLineToGain(svg, game, x, y, target) {
  const series = [];
  let before = null;    // the play before, if it had a down
  for (const p of game.plays) {
    if (p.down === null) { before = null; continue; }
    const toward = target[p.offense] === 100 ? 1 : -1;
    const line = Math.max(0, Math.min(100, p.y + toward * p.distance));
    const last = series.at(-1);
    if (before && last.end === before.play && last.offense === p.offense && last.line === line)
      last.end = p.play;
    else series.push({color: p.color, offense: p.offense, line, start: p.play, end: p.play});
    before = p;
  }
  svg.append('g').selectAll('line')
    .data(series)
    .join('line')
    .attr('x1', s => x(s.start - 0.4)).attr('x2', s => x(s.end + 0.6))
    .attr('y1', s => y(s.line)).attr('y2', s => y(s.line))
    .attr('stroke', s => s.color).attr('stroke-opacity', GAIN.opacity)
    .attr('stroke-width', GAIN.width);
}

// each team's score, a step after each play that scores, so that a touchdown and
// its extra point are two steps; the quarters marked as below, but not labeled.
// Returns a function that marks a play's score after it, or clears the mark for null.
function drawScore(svg, game, x) {
  const {home, away, teams} = game;
  const most = d3.max([home, away], team => game.final_score[team]);
  const y = d3.scaleLinear([0, Math.max(most, 7)], [SCORE.bottom, SCORE.top]).nice(3);

  svg.append('g').selectAll('line')
    .data(y.ticks(3).filter(d => d > 0))
    .join('line')
    .attr('x1', x.range()[0]).attr('x2', x.range()[1])
    .attr('y1', y).attr('y2', y)
    .attr('stroke', '#ddd').attr('shape-rendering', 'crispEdges');
  svg.append('g').selectAll('line')
    .data(game.quarters.filter(q => q.quarter > 1))
    .join('line')
    .attr('x1', q => x(q.play)).attr('x2', q => x(q.play))
    .attr('y1', SCORE.bottom).attr('y2', SCORE.top)
    .attr('stroke', 'black').attr('stroke-width', q => q.quarter === 3 ? 1.5 : 1);

  // from 0-0 at the left edge to the final score at the right
  const line = d3.line(([play]) => x(play), ([, score]) => y(score)).curve(d3.curveStepAfter);
  svg.append('g').selectAll('path')
    .data([home, away])
    .join('path')
    .attr('d', team => line([[x.domain()[0], 0],
                             ...game.plays.map(p => [p.play, p.score[team]]),
                             [x.domain()[1], game.final_score[team]]]))
    .attr('fill', 'none').attr('stroke', team => teams[team].color).attr('stroke-width', 2);

  bothSides(svg, x, axis => axis(y).tickSizeOuter(0).ticks(3));
  axisTitle(svg, x, SCORE, 'score');
  svg.append('rect')
    .attr('x', x.range()[0]).attr('y', SCORE.top)
    .attr('width', x.range()[1] - x.range()[0]).attr('height', SCORE.bottom - SCORE.top)
    .attr('fill', 'none').attr('stroke', 'black').attr('stroke-width', 0.8);

  // a play's mark: a dot on each team's line, and the score after the play, the
  // team ahead on top, beside the dots but inside the panel
  const mark = svg.append('g').style('display', 'none');
  const dots = mark.selectAll('circle').data([home, away]).join('circle').attr('r', 3)
    .attr('fill', team => teams[team].color);
  const scores = mark.selectAll('text').data([home, away]).join('text')
    .attr('class', 'win').attr('dominant-baseline', 'central')
    .attr('fill', team => teams[team].color);
  return play => {
    if (play === null) return mark.style('display', 'none');
    const flip = x(play.play) > x.range()[1] - 120;    // no room on the right
    const middle = Math.max(SCORE.top + 16, Math.min(SCORE.bottom - 16,
      (y(play.score[home]) + y(play.score[away])) / 2));
    const ahead = play.score[home] >= play.score[away] ? home : away;
    mark.style('display', null).attr('transform', `translate(${x(play.play)},0)`);
    dots.attr('cy', team => y(play.score[team]));
    scores.attr('x', flip ? -10 : 10).attr('text-anchor', flip ? 'end' : 'start')
      .attr('y', team => middle + (team === ahead ? -7 : 7))
      .text(team => `${teams[team].nick} ${play.score[team]}`);
  };
}

// a bar for each play of the clock time it took, hanging down to at most
// CLOCK.most seconds, with the quarters marked as above
function drawClock(svg, game, x) {
  const y = d3.scaleLinear([0, CLOCK.most], [CLOCK.top, CLOCK.bottom]).clamp(true);
  const width = Math.max(1, x(1) - x(0) - 1.5);

  svg.append('g').selectAll('line')
    .data(y.ticks(3).filter(d => d > 0))
    .join('line')
    .attr('x1', x.range()[0]).attr('x2', x.range()[1])
    .attr('y1', y).attr('y2', y)
    .attr('stroke', '#ddd').attr('shape-rendering', 'crispEdges');
  svg.append('g').selectAll('line')
    .data(game.quarters.filter(q => q.quarter > 1))
    .join('line')
    .attr('x1', q => x(q.play)).attr('x2', q => x(q.play))
    .attr('y1', CLOCK.bottom).attr('y2', CLOCK.top)
    .attr('stroke', 'black').attr('stroke-width', q => q.quarter === 3 ? 1.5 : 1);

  // each play's down over its bar, in the offense's color; kicks and tries have none
  svg.append('g').selectAll('text')
    .data(game.plays.filter(p => p.down !== null))
    .join('text')
    .attr('x', p => x(p.play)).attr('y', DOWNS)
    .attr('text-anchor', 'middle').attr('dominant-baseline', 'central')
    .attr('fill', p => p.color).attr('class', 'down')
    .text(p => p.down);
  svg.append('text')
    .attr('x', x.range()[0] - 6).attr('y', DOWNS)
    .attr('text-anchor', 'end').attr('dominant-baseline', 'central').attr('class', 'axis-title')
    .text('down');

  const plays = game.plays.filter(p => p.duration !== null);
  svg.append('g').selectAll('rect')
    .data(plays)
    .join('rect')
    .attr('x', p => x(p.play) - width / 2).attr('width', width)
    .attr('y', CLOCK.top).attr('height', p => y(p.duration) - CLOCK.top)
    .attr('fill', BAR);

  // what stopped the clock, under the down; a timeout's in the calling team's color
  const team = p => p.stop === 'timeout' && p.timeouts.length ? game.teams[p.timeouts[0]].color : null;
  svg.append('g').selectAll('g')
    .data(plays.filter(p => STOP[p.stop].symbol || STOP[p.stop].bar))
    .join('g')
    .attr('transform', p => `translate(${x(p.play)},${MARKS})`)
    .each(function (p) { drawStop(d3.select(this), STOP[p.stop], team(p)); });

  // the clock time and what stopped the clock, on hovering anywhere in a play's
  // column of the symbols and the bars, so the short bars are as easy to find as the long
  const clock = seconds => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  svg.append('g').selectAll('rect')
    .data(plays)
    .join('rect')
    .attr('x', p => x(p.play) - (x(1) - x(0)) / 2).attr('width', x(1) - x(0))
    .attr('y', MARKS - 7).attr('height', CLOCK.bottom - MARKS + 7)
    .attr('fill', 'transparent')
    .append('title')
    .text(p => `${p.quarter <= 4 ? `Q${p.quarter}` : 'OT'} ${clock(p.clock)}: ` +
               `${p.duration} second${p.duration === 1 ? '' : 's'}, ${STOP[p.stop].label}` +
               (p.stop === 'timeout' && p.timeouts.length ? ` (${p.timeouts.join(', ')})` : ''));

  bothSides(svg, x, axis => axis(y)
    .tickSizeOuter(0)
    .ticks(3)
    .tickFormat(d => d === 0 ? '' : clock(d)));
  axisTitle(svg, x, CLOCK, 'play duration');
  // the quarters along the bottom, for both panels, the first at the frame
  const quarters = game.quarters;
  svg.append('g')
    .attr('transform', `translate(0,${CLOCK.bottom})`)
    .call(d3.axisBottom(x)
      .tickSizeOuter(0)
      .tickSize(4)
      .tickPadding(2)
      .tickValues(quarters.map(q => q.quarter === 1 ? x.domain()[0] : q.play))
      .tickFormat((_, i) => quarters[i].quarter <= 4 ? `Q${quarters[i].quarter}` : 'OT'));
  svg.append('rect')
    .attr('x', x.range()[0]).attr('y', CLOCK.top)
    .attr('width', x.range()[1] - x.range()[0]).attr('height', CLOCK.bottom - CLOCK.top)
    .attr('fill', 'none').attr('stroke', 'black').attr('stroke-width', 0.8);
}

// the symbol for what stopped the clock, centered on g, in color if given
function drawStop(g, item, color) {
  if (item.bar) {
    g.append('line').attr('y1', -5).attr('y2', 5)
      .attr('stroke', item.bar).attr('stroke-width', 2.5);
    return;
  }
  g.append('path')
    .attr('transform', `rotate(${item.rotate ?? 0})`)
    .attr('d', item.symbol())
    .attr('fill', item.fill ? (color ?? item.fill) : 'none')
    .attr('stroke', item.stroke ?? 'none').attr('stroke-width', 1.2);
}

// the home team's chance of winning, up for the home team as in the game graph,
// with the area between it and even shaded in the color of the team ahead. The
// data has the chance before each play, so the chance after a play is the next
// play's, or the result after the last; it steps at each play, like the score,
// and holds across a turnover's second column. Returns a function that marks a
// play's chance after it, with both teams', or clears the mark for null.
function drawWinProbability(svg, game, x) {
  const {home, away, teams} = game;
  const y = d3.scaleLinear([0, 1], [WIN.bottom, WIN.top]);
  const [left, right] = x.range();
  const result = (1 + Math.sign(game.final_score[home] - game.final_score[away])) / 2;
  const after = new Map();    // play -> the home team's chance after it
  let next = result;
  for (const p of game.plays.slice().reverse()) {
    after.set(p, next);
    if (p.home_wp !== null) next = p.home_wp;
  }
  const points = [[x.domain()[0], next], ...game.plays.map(p => [p.play, after.get(p)]),
                  [x.domain()[1], result]];

  // the same area twice, each clipped to its team's half
  const area = d3.area(([play]) => x(play), y(0.5), ([, chance]) => y(chance))
    .curve(d3.curveStepAfter);
  for (const [team, top] of [[home, WIN.top], [away, y(0.5)]]) {
    const id = `win-${team}`;
    svg.append('clipPath').attr('id', id).append('rect')
      .attr('x', left).attr('width', right - left)
      .attr('y', top).attr('height', (WIN.bottom - WIN.top) / 2);
    svg.append('path').attr('d', area(points)).attr('clip-path', `url(#${id})`)
      .attr('fill', teams[team].color).attr('fill-opacity', 0.35);
  }
  svg.append('g').selectAll('line')
    .data([0.25, 0.5, 0.75])
    .join('line')
    .attr('x1', left).attr('x2', right)
    .attr('y1', y).attr('y2', y)
    .attr('stroke', d => d === 0.5 ? '#999' : '#ddd').attr('shape-rendering', 'crispEdges');
  svg.append('g').selectAll('line')
    .data(game.quarters.filter(q => q.quarter > 1))
    .join('line')
    .attr('x1', q => x(q.play)).attr('x2', q => x(q.play))
    .attr('y1', WIN.bottom).attr('y2', WIN.top)
    .attr('stroke', 'black').attr('stroke-width', q => q.quarter === 3 ? 1.5 : 1);
  svg.append('path')
    .attr('d', d3.line(([play]) => x(play), ([, chance]) => y(chance))
      .curve(d3.curveStepAfter)(points))
    .attr('fill', 'none').attr('stroke', '#333').attr('stroke-width', 1.2);

  // which way is whose; in the game graph a team's name is at the end it defends
  svg.append('g').selectAll('text')
    .data([[home, WIN.top + 9], [away, WIN.bottom - 9]])
    .join('text')
    .attr('x', left + 5).attr('y', ([, at]) => at)
    .attr('dominant-baseline', 'central')
    .attr('fill', ([team]) => teams[team].color).attr('class', 'win')
    .text(([team]) => `${teams[team].nick} win`);
  // the chance of the team on that side
  bothSides(svg, x, axis => axis(y)
    .tickSizeOuter(0)
    .tickValues([0, 0.5, 1])
    .tickFormat(d => 50 + Math.abs(d - 0.5) * 100));
  axisTitle(svg, x, WIN, 'win %');
  svg.append('rect')
    .attr('x', left).attr('y', WIN.top)
    .attr('width', right - left).attr('height', WIN.bottom - WIN.top)
    .attr('fill', 'none').attr('stroke', 'black').attr('stroke-width', 0.8);

  const mark = svg.append('g').style('display', 'none');
  mark.append('circle').attr('r', 3);
  const chances = mark.selectAll('text').data([home, away]).join('text')
    .attr('class', 'win').attr('dominant-baseline', 'central')
    .attr('fill', team => teams[team].color);
  return play => {
    if (play === null) return mark.style('display', 'none');
    const chance = after.get(play);
    const at = y(chance);
    const flip = x(play.play) > right - 120;    // no room on the right
    // beside the dot, but inside the panel
    const middle = Math.max(WIN.top + 16, Math.min(WIN.bottom - 16, at));
    const percent = Math.round(chance * 100);
    const certain = play === game.plays.at(-1);    // only once the game is over
    mark.style('display', null).attr('transform', `translate(${x(play.play)},0)`);
    mark.select('circle').attr('cy', at);
    chances.attr('x', flip ? -10 : 10).attr('text-anchor', flip ? 'end' : 'start')
      .attr('y', (_, i) => middle + (i === 0 ? -7 : 7))
      .text(team => {
        const its = team === home ? percent : 100 - percent;
        return `${teams[team].nick} ${certain ? its : its === 100 ? '>99' : its === 0 ? '<1' : its}%`;
      });
  };
}

// a y axis on both sides of a panel: make(d3.axisLeft), then make(d3.axisRight)
function bothSides(svg, x, make) {
  svg.append('g').attr('transform', `translate(${x.range()[0]},0)`).call(make(d3.axisLeft));
  svg.append('g').attr('transform', `translate(${x.range()[1]},0)`).call(make(d3.axisRight));
}

// a panel's name, up the left side, outside its axis
function axisTitle(svg, x, panel, text) {
  const middle = (panel.top + panel.bottom) / 2;
  svg.append('text')
    .attr('transform', `translate(${x.range()[0] - 40},${middle}) rotate(-90)`)
    .attr('text-anchor', 'middle').attr('dominant-baseline', 'central').attr('class', 'axis-title')
    .text(text);
}

// the legend for the clock's symbols, into an HTML element, one to a line; the
// stops that have none, last as a note
export function drawClockLegend(element) {
  const marked = STOPS.filter(item => item.symbol || item.bar);
  const item = d3.select(element).selectAll('ul').data([marked]).join('ul')
    .selectAll('li').data(items => items).join('li');
  item.append('svg').attr('class', 'swatch').attr('viewBox', '-7 -7 14 14')
    .each(function (stop) { drawStop(d3.select(this).append('g'), stop); });
  item.append('span').text(stop => stop.label);
  d3.select(element).selectAll('p').data([null]).join('p').attr('class', 'note')
    .text('A timeout\u2019s triangle is in the color of the team that called it. ' +
          'No symbol: the clock kept running, the ball changed hands, or the quarter ended.');
}
