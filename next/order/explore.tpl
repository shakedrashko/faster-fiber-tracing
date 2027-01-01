<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Fiber traces in CT sections</title>
<style>
*{box-sizing:border-box}
body{background:#edf3f1;color:#102f37;max-width:1080px;margin:auto;padding:2.5vw;font:17px/1.47 system-ui,sans-serif}
h1{font-size:clamp(26px,4vw,39px);line-height:1.1;margin:0 0 .4em;letter-spacing:-.02em}
header p{margin:.45em 0 1.2em;max-width:80ch}
header small{font-weight:700;color:#006655;letter-spacing:.07em;display:block;margin-bottom:1em}
nav,footer{display:flex;align-items:center;gap:.6em;flex-wrap:wrap}
select,button{font:inherit;font-weight:600;background:#fff;color:#153841;border:1px solid #9bafac;cursor:pointer;padding:.45em .8em;border-radius:.4em}
button:hover,select:hover{border-color:#0c7669;background:#e0f4ee}
:focus-visible{outline:3px solid #008875;outline-offset:2px}
#toggle{margin-left:auto;background:#075348;color:white}
figure{margin:.8em 0;background:#0d232a;color:#fff;border-radius:.6em;overflow:hidden}
svg{display:block;width:100%;background:#101820}
figcaption{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:.2em .8em;padding:.6em .9em;font-size:.92em}
#coords{color:#bfe5e3;font-variant-numeric:tabular-nums}
#slider{display:block;width:100%;margin:0;accent-color:#006758;cursor:pointer}
#status{font-weight:600;min-width:7em;text-align:center;font-variant-numeric:tabular-nums}
.explain{max-width:90ch;color:#345158;font-size:.95em}
footer{font-size:.88em;border-top:1px solid #b4c6c2;padding-top:.8em;color:#36595d}
a{color:#00574d}
@media(max-width:590px){body{padding:16px;font-size:15px}nav{gap:.45em}select{width:100%}button{padding:.4em .52em}#status{min-width:0}#toggle{margin-left:0}figcaption{font-size:.88em}}
</style>
<header>
<small>VOLUME CARTOGRAPHER &nbsp; / &nbsp; CAPPED SEARCH</small>
<h1>Follow the fibers through the scan</h1>
<p id="summary"></p>
</header>
<nav aria-label="Explore the recorded pieces">
<select id="site" aria-label="Scroll"></select>
<button id="prev" type="button" aria-label="Previous piece">Previous</button>
<span id="status" role="status"></span>
<button id="next" type="button" aria-label="Next piece">Next</button>
<button id="toggle" type="button" aria-pressed="true">Hide path</button>
</nav>
<figure>
<svg viewBox="0 0 417 161" role="img" aria-labelledby="desc">
<title id="desc">Oblique CT section</title>
<image id="ct" x="-.5" y="-.5" width="418" height="162" preserveAspectRatio="none"/>
<g id="overlay" transform="translate(.5 .5)" fill="none" stroke-linecap="round">
<path id="halo" stroke="#092831" stroke-width="2.7"/>
<path id="line" stroke="#27ffdb" stroke-width="1.45"/>
</g>
</svg>
<figcaption><span id="count"></span><span id="coords"></span></figcaption>
</figure>
<input aria-label="Select a piece in this scroll" type="range" min="1" value="1" id="slider">
<p class="explain">The green line shows the part of a 3D path within eight base voxels of this plane. A gap can mean the path leaves the plane. Each view spans 416 base voxels, with contrast set separately for that section. Toggle the path to inspect the CT alone.</p>
<p class="explain">The original one-worker tracer, the updated one-worker search and the ordered four-worker run produced identical compressed tiles here. This checks agreement between builds. Where neighboring layers touch, a section alone may not tell you which layer a fiber belongs to.</p>
<footer>Derived from Vesuvius Challenge scans and predictions.
<a href="https://scrollprize.org/data#how-to-cite">Data credits</a>
<a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>
</footer>
<script type="application/json" id="cases">_SECTIONS_</script>
<script>
'use strict'
const el = key => document.getElementById(key)
const cases = JSON.parse(el('cases').textContent)
const names = Object.keys(cases)
let site = 0, pos = 0, visible = true
for (const name of names) {
  const item = document.createElement('option')
  item.textContent = name
  item.value = name
  el('site').append(item)
}
const total = names.reduce((sum, name) => sum + cases[name].length, 0)
el('summary').textContent = 'Inspect all ' + total + ' pieces in ' +
  (names.length === 1 ? 'this region' : 'these six test regions') +
  '. Each view cuts through the middle sample of one piece, starting with the piece nearest the center.'
function show() {
  const name = names[site], group = cases[name], frame = group[pos]
  el('site').value = name
  el('slider').max = group.length
  el('slider').value = pos + 1
  el('status').textContent = (pos + 1) + ' of ' + group.length
  el('desc').textContent = name + ' CT, piece ' + (pos + 1) + (visible ? ' with path' : '')
  el('ct').setAttribute('href', 'data:image/png;base64,' + frame.png)
  const d = frame.lines.map(row => 'M' + row.slice(0,2).join(',') + 'L' + row.slice(2).join(',')).join('')
  for (const key of ['line','halo']) el(key).setAttribute('d',d)
  el('overlay').setAttribute('display',visible ? 'inline' : 'none')
  el('toggle').setAttribute('aria-pressed',String(visible))
  el('toggle').textContent = visible ? 'Hide path' : 'Show path'
  el('count').textContent = name + '  /  ' + frame.points + ' samples along the whole piece'
  el('coords').textContent = 'Middle sample (x, y, z)  ' + frame.xyz.join(', ')
}
function step(delta) {
  pos += delta
  if (pos < 0 || pos >= cases[names[site]].length) {
    site = (site + delta + names.length) % names.length
    pos = delta < 0 ? cases[names[site]].length - 1 : 0
  }
  show()
}
el('site').onchange = () => {site = names.indexOf(el('site').value); pos = 0; show()}
el('slider').oninput = () => {pos = Number(el('slider').value) - 1; show()}
el('next').onclick = () => step(1)
el('prev').onclick = () => step(-1)
el('toggle').onclick = () => {visible = !visible; show()}
show()
</script>
</html>
