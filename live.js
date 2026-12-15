const params = new URLSearchParams(location.search);
const byId = id => document.getElementById(id);
const label = rule === 'bolaRule' ? 'BolaRule' : 'ThroughputRule';
document.title = label + ' · Adaptive streaming';
byId('rule-name').textContent = label;
byId('trial').textContent = 'Pair ' + params.get('pair') + ' / ' + params.get('pairs');
const graph = byId('history');
function draw(state) {
  const rect = graph.getBoundingClientRect();
  const w = Math.round(rect.width), h = Math.round(rect.height);
  const scale = window.devicePixelRatio || 1;
  if (graph.width !== Math.round(w*scale) || graph.height !== Math.round(h*scale)) {
    graph.width = Math.round(w*scale); graph.height = Math.round(h*scale);
  }
  const c = graph.getContext('2d');
  c.setTransform(scale,0,0,scale,0,0); c.clearRect(0,0,w,h);
  const end = Math.max(90, state.time_s || 0);
  const x = t => 36+(w-57)*t/end;
  const y = rate => h-20-(h-31)*rate/3.2;
  for (const [a,b] of state.pulses) {
    c.fillStyle='#493e37'; c.fillRect(x(a),4,x(b)-x(a),h-24);
  }
  c.font='12px sans-serif'; c.fillStyle='#b3c7cb';
  for (const v of [0,1.5,3]) {
    c.fillText(String(v),4,y(v)+3); c.strokeStyle='#385058';
    c.beginPath(); c.moveTo(x(0),y(v)); c.lineTo(x(end),y(v)); c.stroke();
  }
  for(const t of [0,20,40,60,80]) c.fillText(t+' s',x(t)-4,h-2);
  if (!state.requests.length) return;
  c.strokeStyle='#87e1d5'; c.lineWidth=2.7; c.beginPath();
  let last = state.requests[0].bitrate_mbps;
  c.moveTo(x(0),y(last));
  for(const r of state.requests){
    c.lineTo(x(r.time_s),y(last)); last=r.bitrate_mbps; c.lineTo(x(r.time_s),y(last));
  }
  c.lineTo(x(state.time_s),y(last)); c.stroke(); c.lineWidth=1;
}

async function refresh() {
  try {
    const response = await fetch('/live-state', {cache:'no-store'});
    if (!response.ok) throw Error('Unavailable');
    const state = await response.json();
    const rows = state.requests;
    const last = rows[rows.length-1];
    const playing = rows.find(r => r.segment === Math.min(45,1+Math.floor(video.currentTime/2)));
    const elapsed = state.time_s;
    const pulse = state.pulses.findIndex(([a,b]) => elapsed !== null && a<=elapsed && elapsed<b);
    byId('cap').textContent = state.cap_mbps.toFixed(2);
    byId('cap').classList.toggle('low',pulse>=0);
    byId('phase').textContent = pulse>=0 ? 'Bandwidth drop '+(pulse+1)+' of 3' : 'Baseline cap';
    byId('rate').textContent = last ? last.bitrate_mbps.toFixed(2) : '—';
    byId('playing-rate').textContent = playing && start!==null ? playing.bitrate_mbps.toFixed(2) : '—';
    byId('buffer').textContent = (samples[samples.length-1]?.buffer ?? 0).toFixed(1);
    byId('clock').textContent = (elapsed ?? 0).toFixed(1)+' s';
    byId('status').textContent = video.ended ? 'Playback complete' : (waiting!==null ? 'Rebuffering' : start===null ? 'Starting playback' : 'Playing');
    draw(state);
    if(video.ended) return;
  } catch(e) {byId('status').textContent='Reconnecting to local measurement server';}
  setTimeout(refresh,500);
}
refresh();
