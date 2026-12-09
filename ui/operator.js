let dashboardState, selectedLocationId, googleMap;
let activeTab = 'operations', busy = false, simulationTimer, progressionTimer;
let markers = [], circles = [], mapSignature = '', stateSignature = '';
const planner = new RoutePlanner(() => googleMap);
const activeIncident = id => dashboardState.incidents.find(item => item.location === id && ['pending', 'verified'].includes(item.status));
const priorityFor = id => activeIncident(id)?.status === 'verified' ? 'P1' : dashboardState.latest[id]?.priority || 'Unknown';
const priorityLabel = priority => ({P1: 'Urgent', P2: 'Review', P3: 'Watch', Normal: 'Normal', Unknown: 'No evidence'})[priority];
const locationFor = id => dashboardState.locations.find(item => item.id === id);

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function selectCamera(id) {
  if (selectedLocationId !== id) {
    byId('decisionReason').value = '';
    byId('message').textContent = '';
  }
  selectedLocationId = id;
  render();
}

function renderQueue() {
  const queue = byId('reviewQueue');
  queue.replaceChildren();
  const pending = dashboardState.incidents.filter(item => item.status === 'pending').sort((a, b) =>
    (priorityFor(a.location) === 'P1' ? 0 : 1) - (priorityFor(b.location) === 'P1' ? 0 : 1) || a.created.localeCompare(b.created));
  if (!pending.length) queue.append(element('p', 'All caught up. No incidents awaiting review.', 'empty'));
  for (const incident of pending) {
    const item = element('button', '', 'queue-entry' + (incident.location === selectedLocationId ? ' selected' : ''));
    item.setAttribute('aria-pressed', String(incident.location === selectedLocationId));
    item.append(element('span', priorityLabel(priorityFor(incident.location)), 'tag ' + priorityFor(incident.location)),
      element('strong', locationFor(incident.location).name), element('small', 'Reported ' + singaporeTime(incident.created)));
    item.onclick = () => selectCamera(incident.location);
    queue.append(item);
  }
}

function renderWarnings() {
  for (const target of ['operatorWarnings', 'publicWarnings']) {
    const container = byId(target);
    container.replaceChildren();
    if (!dashboardState.warnings.length) container.append(element('p', 'No active published demo warnings.', 'empty'));
    for (const warning of dashboardState.warnings) {
      const item = element('article', '', 'warning');
      item.append(element('strong', warning.name + ' · Verified demo flood'),
        element('p', 'Published ' + singaporeTime(warning.published_at) + '. Avoid the demonstration zone.'));
      if (target === 'operatorWarnings') {
        const button = element('button', 'Review clearance', 'secondary');
        button.onclick = () => selectCamera(warning.location);
        item.append(button);
      }
      container.append(item);
    }
  }
}

function renderHistory(id) {
  const evidence = dashboardState.historical_evidence[id];
  byId('historyReports').textContent = evidence.report_count + ' matching imported PUB records' +
    (evidence.latest_report_at ? ' · latest ' + singaporeTime(evidence.latest_report_at) : ' · none imported');
  byId('historyRain').textContent = evidence.rainfall
    ? `Before latest report: ${evidence.rainfall.rain30} mm / 30 min · ${evidence.rainfall.rain60} mm / 60 min · station ${evidence.rainfall.station}`
    : 'No complete nearby rainfall window for the latest report.';
  const work = evidence.applicable_work || evidence.works;
  byId('historyWorks').textContent = work
    ? work.name + ' · ' + work.completed_at.slice(0, 10) + ' · ' + work.scope +
      (evidence.applicable_work ? ` · ${evidence.before_count} reports before / ${evidence.after_count} after` : '')
    : 'No applicable completed works documented in imported records.';
  byId('historySource').hidden = !work;
  if (work) byId('historySource').href = work.source_url;
  for (const [id, field] of [['historyOutlook', 'outlook'], ['historyComparison', 'comparison'],
    ['historyRecommendation', 'recommendation'], ['historyCoverage', 'coverage_note']]) byId(id).textContent = evidence[field];
}

function renderEvidence() {
  const location = locationFor(selectedLocationId);
  if (!location) return;
  const assessment = dashboardState.latest[location.id];
  const frame = dashboardState.frames[location.id];
  const incident = activeIncident(location.id);
  const priority = priorityFor(location.id);
  byId('evidenceTitle').textContent = location.name + ' · Camera evidence';
  byId('evidenceImage').hidden = !frame;
  if (frame) byId('evidenceImage').src = 'data:image/jpeg;base64,' + frame.jpeg;
  byId('evidenceTime').textContent = assessment ? 'Updated ' + singaporeTime(assessment.time) : 'No frame available';
  byId('evidencePriority').className = 'tag ' + priority;
  byId('evidencePriority').textContent = priorityLabel(priority);
  byId('detectionSummary').textContent = assessment?.status === 'dismissed' ? 'Detection reviewed and declined. Monitoring continues.'
    : assessment?.status === 'cleared' ? 'Operator confirmed clearance. Warning withdrawn.'
    : !assessment ? 'No detection evidence available.' : assessment.detection.detected
    ? (assessment.detection.persistent ? 'Persistent flooding detected. Review the visual evidence.' : 'Possible flooding detected. Review the visual evidence.')
    : 'No flooding detected in the latest frame.';
  byId('waterCoverage').textContent = assessment ? Math.round(assessment.detection.coverage * 100) + '%' : '-';
  byId('rainfallMetric').textContent = assessment ? assessment.weather.rainfall + ' mm' : '-';
  byId('riskMetric').textContent = assessment ? assessment.prediction.level : '-';
  byId('decisionFields').hidden = !incident;
  byId('decisionStatus').textContent = incident?.status === 'pending' ? 'Review the frame, then approve or decline the warning.'
    : incident?.status === 'verified' ? 'Warning published. Confirm clearance only after checking the road is clear.' : 'No incident awaiting a decision.';
  document.querySelectorAll('[data-decision]').forEach(button => {
    button.hidden = incident?.status === 'pending' ? button.dataset.decision === 'cleared' : button.dataset.decision !== 'cleared';
  });
  renderHistory(location.id);
}

function renderCameraWall() {
  const wall = byId('cameraWall');
  wall.replaceChildren();
  for (const location of dashboardState.locations) {
    const tile = element('button', '', 'camera-tile' + (location.id === selectedLocationId ? ' selected' : ''));
    tile.setAttribute('aria-pressed', String(location.id === selectedLocationId));
    const image = element('img');
    image.alt = 'Simulated camera at ' + location.name;
    const frame = dashboardState.frames[location.id];
    if (frame) image.src = 'data:image/jpeg;base64,' + frame.jpeg;
    else image.hidden = true;
    tile.append(image, element('span', location.name + ' · ' + priorityLabel(priorityFor(location.id))));
    tile.onclick = () => selectCamera(location.id);
    wall.append(tile);
  }
}

function renderMap() {
  if (!googleMap) return;
  const signature = JSON.stringify([activeTab, dashboardState.warnings, dashboardState.locations.map(item => priorityFor(item.id))]);
  if (signature === mapSignature) return;
  mapSignature = signature;
  markers.forEach(marker => marker.setMap(null));
  circles.forEach(circle => circle.setMap(null));
  markers = []; circles = [];
  const colors = {P1: '#c83c3c', P2: '#e18a19', P3: '#c9a021', Normal: '#25815c', Unknown: '#71838b'};
  for (const location of dashboardState.locations) {
    const warning = dashboardState.warnings.find(item => item.location === location.id);
    if (activeTab === 'warnings' && !warning) continue;
    const position = {lat: location.lat, lng: location.lng};
    const marker = new google.maps.Marker({map: googleMap, position, title: location.name,
      icon: {path: google.maps.SymbolPath.CIRCLE, scale: 8, fillColor: colors[priorityFor(location.id)],
        fillOpacity: 1, strokeColor: 'white', strokeWeight: 2}});
    marker.addListener('click', () => selectCamera(location.id));
    markers.push(marker);
    if (warning) circles.push(new google.maps.Circle({map: googleMap, center: position, radius: warning.radius_m,
      fillColor: '#c83c3c', fillOpacity: .22, strokeColor: '#c83c3c', strokeWeight: 2}));
  }
}

function render() {
  if (!dashboardState) return;
  byId('cameraCount').textContent = dashboardState.locations.length;
  byId('pendingCount').textContent = dashboardState.incidents.filter(item => item.status === 'pending').length;
  byId('warningCount').textContent = dashboardState.warnings.length;
  renderQueue(); renderWarnings(); renderEvidence(); renderCameraWall(); renderMap();
  byId('officialCount').textContent = `NEA: ${dashboardState.history.NEA} records · PUB: ${dashboardState.history.PUB} records`;
  byId('matches').textContent = dashboardState.matches.length
    ? dashboardState.matches.map(match => `${match.internal_id.slice(0, 8)} ↔ ${match.official_id} (unconfirmed)`).join(' | ')
    : 'No matching candidates. Simulated observations do not corroborate real incidents.';
  byId('simulationInfo').textContent = dashboardState.seed == null ? 'No islandwide seed assigned.'
    : 'Scenario seed ' + dashboardState.seed + ' · ' + Object.keys(dashboardState.scenarios).length + ' cameras assigned.';
}

function applyState(state) {
  const signature = JSON.stringify(state);
  const oldIncident = dashboardState && selectedLocationId ? activeIncident(selectedLocationId)?.id : null;
  dashboardState = state;
  if (!selectedLocationId) selectedLocationId = (state.incidents.find(item => item.status === 'pending' && priorityFor(item.location) === 'P1')
    || state.incidents.find(item => item.status === 'pending'))?.location || state.locations[0].id;
  if (oldIncident && oldIncident !== activeIncident(selectedLocationId)?.id) byId('decisionReason').value = '';
  planner.setWarnings(state.warnings);
  planner.setFeedAvailable(true);
  byId('connection').dataset.state = 'ready';
  byId('connectionText').textContent = 'Connected · checked ' + singaporeTime(new Date().toISOString());
  if (signature !== stateSignature) { render(); stateSignature = signature; }
}

function setBusy(value) {
  busy = value;
  for (const id of ['randomise', 'nextFrame', 'simulate', 'importButton', 'replayButton', 'saveWork', 'retry']) byId(id).disabled = value;
  document.querySelectorAll('[data-decision]').forEach(button => button.disabled = value);
}

async function runAction(action, payload, target = 'message', receivesState = true) {
  if (busy) return false;
  setBusy(true);
  if (payload !== undefined) byId(target).textContent = 'Processing…';
  try {
    const result = await requestApi(action, payload);
    if (receivesState) applyState(result);
    else if (['import', 'save_drainage_work'].includes(action)) applyState(await requestApi('state'));
    if (payload !== undefined) byId(target).textContent = 'Done.';
    return result;
  } catch (error) {
    byId(target).textContent = error.message;
    // Conservatively invalidate routes whenever current server state is uncertain.
    planner.setFeedAvailable(false);
    byId('connection').dataset.state = 'error';
    byId('connectionText').textContent = 'Update failed. ' + error.message;
    return false;
  } finally { setBusy(false); }
}

document.querySelectorAll('[data-decision]').forEach(button => button.onclick = async () => {
  if (busy || !dashboardState) return;
  const incident = activeIncident(selectedLocationId);
  const reason = byId('decisionReason').value.trim(), status = button.dataset.decision;
  if (!incident || !reason) { byId('message').textContent = 'Enter a decision reason.'; byId('decisionReason').focus(); return; }
  const evidenceTime = dashboardState.latest[selectedLocationId]?.time;
  const question = {verified: 'Publish this simulated flood warning?', dismissed: 'Decline this warning?', cleared: 'Confirm clearance and withdraw the warning?'}[status];
  if (!confirm(question)) return;
  if (await runAction('decide', {location: selectedLocationId, incident_id: incident.id, evidence_time: evidenceTime, status, reason})) {
    byId('decisionReason').value = '';
    byId('message').textContent = {verified: 'Warning published.', dismissed: 'Warning declined.', cleared: 'Warning withdrawn.'}[status];
  }
});

const tabs = [...document.querySelectorAll('[data-tab]')];
tabs.forEach((button, index) => {
  button.onclick = () => {
    activeTab = button.dataset.tab;
    tabs.forEach(tab => { tab.setAttribute('aria-selected', String(tab === button)); tab.tabIndex = tab === button ? 0 : -1; });
    document.querySelectorAll('.tab-panel').forEach(panel => panel.hidden = panel.id !== activeTab);
    byId(activeTab === 'warnings' ? 'publicMapArea' : 'operatorMapArea').append(byId('mapCard'));
    byId('routeControls').hidden = activeTab !== 'warnings';
    if (activeTab !== 'warnings') planner.clear();
    if (googleMap) google.maps.event.trigger(googleMap, 'resize');
    if (dashboardState) renderMap();
  };
  button.onkeydown = event => {
    let next;
    if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
    if (event.key === 'ArrowLeft') next = (index + tabs.length - 1) % tabs.length;
    if (event.key === 'Home') next = 0;
    if (event.key === 'End') next = tabs.length - 1;
    if (next !== undefined) { event.preventDefault(); tabs[next].focus(); tabs[next].click(); }
  };
});

function stopFeed() { clearInterval(simulationTimer); simulationTimer = null; byId('stream').textContent = 'Start simulated feed'; }
function stopProgression() { clearInterval(progressionTimer); progressionTimer = null; byId('progression').textContent = 'Play flood progression'; }
byId('randomise').onclick = () => { stopProgression(); return runAction('randomise', {seed: byId('seed').value}, 'simulationInfo'); };
byId('nextFrame').onclick = () => runAction('simulate_all', {}, 'simulationInfo');
byId('simulate').onclick = () => { stopProgression(); return runAction('simulate_scenario', {location: byId('simulationLocation').value, scenario: byId('scenario').value}, 'adminInfo'); };
byId('stream').onclick = () => {
  if (!dashboardState) return;
  if (simulationTimer) return stopFeed();
  stopProgression();
  simulationTimer = setInterval(() => runAction('simulate_all', {}, 'simulationInfo'), 2200);
  byId('stream').textContent = 'Pause simulated feed';
};
byId('progression').onclick = () => {
  if (!dashboardState) return;
  if (progressionTimer) return stopProgression();
  stopFeed();
  const location = byId('simulationLocation').value;
  const stages = ['dry', 'rain', 'possible', 'flood', 'flood', 'clear'];
  let index = 0;
  const advance = async () => {
    if (busy) return;
    if (index >= stages.length) return stopProgression();
    const scenario = stages[index];
    if (await runAction('simulate_scenario', {location, scenario}, 'adminInfo')) {
      byId('adminInfo').textContent = 'Progression: ' + scenario;
      index++;
    }
  };
  progressionTimer = setInterval(advance, 2300);
  byId('progression').textContent = 'Stop progression';
  advance();
};

const today = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10);
byId('date').value = today;
for (const id of ['date', 'workCompleted', 'workPublished']) byId(id).max = today;
byId('importButton').onclick = async () => {
  if (!byId('date').value) { byId('importInfo').textContent = 'Choose a historical date.'; return; }
  const result = await runAction('import', {source: byId('source').value, date: byId('date').value}, 'importInfo', false);
  if (result) byId('importInfo').textContent = `${result.added} added · ${result.updated} updated · ${result.total} distinct records`;
};
byId('replayButton').onclick = async () => {
  if (!byId('replayTime').value) { byId('replayInfo').textContent = 'Choose a historical time.'; return; }
  const timestamp = byId('replayTime').value.length === 16 ? byId('replayTime').value + ':00' : byId('replayTime').value;
  const result = await runAction('replay', {location: byId('replayLocation').value, timestamp: timestamp + '+08:00'}, 'replayInfo', false);
  if (result) byId('replayInfo').textContent = `30 min: ${result.window.rain30} mm · 60 min: ${result.window.rain60} mm · ${result.prediction.level} demo risk. ${result.assumptions}`;
};
byId('saveWork').onclick = async () => {
  const project = {id: byId('workId').value.trim(), location: byId('workLocation').value, name: byId('workName').value.trim(),
    completed_at: byId('workCompleted').value + 'T00:00:00+08:00', published_at: byId('workPublished').value + 'T00:00:00+08:00',
    source_url: byId('workSource').value.trim(), scope: byId('workScope').value.trim(), site_scope_verified: byId('workVerified').checked};
  if (await runAction('save_drainage_work', project, 'workInfo', false)) byId('workInfo').textContent = 'Project saved. Date-only entries use the start of the Singapore day.';
};
byId('retry').onclick = () => initialise();
byId('signOut').onclick = async () => {
  stopFeed(); stopProgression();
  try { await requestApi('logout', {}); location.href = '/admin'; }
  catch (error) { byId('connectionText').textContent = 'Sign-out failed. ' + error.message; }
};
let initialised = false;
async function initialise() {
  const result = await runAction('state');
  if (!result || initialised) return;
  initialised = true;
  for (const location of result.locations) {
    for (const id of ['simulationLocation', 'replayLocation', 'workLocation']) {
      const option = element('option', location.name); option.value = location.id; byId(id).append(option);
    }
  }
  loadGoogleMaps(result.map_key, async () => {
    const {Map} = await google.maps.importLibrary('maps');
    byId('map').replaceChildren();
    googleMap = new Map(byId('map'), {center: {lat: 1.3521, lng: 103.8198}, zoom: 11, mapTypeId: 'roadmap',
      restriction: {latLngBounds: {north: 1.49, south: 1.16, west: 103.59, east: 104.10}, strictBounds: false}});
    byId('mapNote').textContent = 'Google Maps · actual roads and published demo warning zones.';
    planner.setMapReady(true); renderMap();
  }, () => planner.setMapReady(false));
}
setInterval(() => { if (!simulationTimer && !progressionTimer && !document.hidden) initialise(); }, 5000);
window.addEventListener('pagehide', () => { stopFeed(); stopProgression(); });
initialise();
