// The about page: the example game, drawn as on the game page, with numbered
// markers that the list below it explains. With ?image, only the graph, at its
// own size, for the README's copy (scripts/example-image.sh).

import {LAYOUT, drawClockLegend, drawGame} from './draw.js';

const GAME = '2018_18_PHI_CHI';    // the Eagles at the Bears, the "Double Doink" playoff game
const COLOR = '#c2410c';           // the markers', a color no team here uses

const {SCORE, WIN, MARKS, CLOCK} = LAYOUT;

const image = new URLSearchParams(location.search).has('image');
document.body.classList.toggle('image', image);

const game = await d3.json(`games/${GAME.slice(0, 4)}/${GAME}.json`);
const svg = document.getElementById('example');
const {x, y} = drawGame(svg, game);
const legend = document.getElementById('clock-legend');
if (legend) drawClockLegend(legend);

const play = n => game.plays.find(p => p.play === n);
const segment = n => game.segments.find(s => s.play[0] === n);
const label = score => game.labels.find(l => l.score === score && l.team === 'PHI');
const middle = s => [x((s.play[0] + s.play[1]) / 2), y((s.y[0] + s.y[1]) / 2)];

// each marker: what it points at, in the viewBox's pixels, and where the number
// sits relative to it; the numbers are those of the list on the page
const NUMBERS = [
  {n: 1, at: [x(1), y(play(1).y)], dx: 20, dy: -34},                    // the opening kickoff
  {n: 2, at: middle(segment(144)), dx: -40, dy: -26},                    // the Eagles' last drive
  {n: 3, at: [x(143), y(play(143).y)], dx: 26, dy: -26},                 // a first down
  {n: 4, at: [x(133.5), y(play(132).y - play(132).distance)], dx: 0, dy: -30},    // the line to gain
  {n: 5, at: [x(56), y(-3)], dx: 28, dy: -16},                           // an interception in the end zone
  {n: 6, at: middle(segment(94)), dx: 26, dy: 22},                       // a play called back
  {n: 7, at: [x(label(16).play) + 10, y(-6)], dx: 30, dy: -16},          // the Eagles' last score
  {n: 8, at: [x(152), SCORE.top + (SCORE.bottom - SCORE.top) * 0.2], dx: -34, dy: 16},    // the score, 16 of 20
  {n: 9, at: [x(159), (WIN.top + WIN.bottom) / 2 + 12], dx: -40, dy: 12},    // the chance of winning
  {n: 10, at: [x(149), MARKS + 4], dx: 0, dy: 66},                       // the downs, and timeouts
  {n: 11, at: [x(157), CLOCK.top + 6], dx: 22, dy: 46},                  // the clock bars
];

const marks = d3.select(svg).append('g').attr('class', 'example-marks')
  .selectAll('g').data(NUMBERS).join('g');
marks.append('line')
  .attr('x1', m => m.at[0]).attr('y1', m => m.at[1])
  .attr('x2', m => m.at[0] + m.dx).attr('y2', m => m.at[1] + m.dy)
  .attr('stroke', COLOR).attr('stroke-width', 1.5);
marks.append('circle')
  .attr('cx', m => m.at[0] + m.dx).attr('cy', m => m.at[1] + m.dy).attr('r', 10)
  .attr('fill', COLOR).attr('stroke', 'white').attr('stroke-width', 1.5);
marks.append('text')
  .attr('x', m => m.at[0] + m.dx).attr('y', m => m.at[1] + m.dy)
  .attr('text-anchor', 'middle').attr('dominant-baseline', 'central')
  .attr('fill', 'white').attr('class', 'example-number')
  .text(m => m.n);
