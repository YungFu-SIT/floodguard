/* Dependency-free logic tests. These do not claim to render a browser. */
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = name => fs.readFileSync(path.join(__dirname, '../ui', name), 'utf8');

function environment() {
  const elements = new Map();
  const timers = [];
  function element() {
    return {value: '', disabled: false, textContent: '', dataset: {}, children: [], handlers: {}, hidden: false,
      addEventListener(event, fn) { this.handlers[event] = fn; },
      setAttribute(key, value) { this[key] = value; },
      append(...children) { this.children.push(...children); },
      replaceChildren(...children) { this.children = children; }, focus() { this.focused = true; }};
  }
  const get = id => { if (!elements.has(id)) elements.set(id, element()); return elements.get(id); };
  const context = vm.createContext({console, AbortController, setTimeout, clearTimeout, Date, URL,
    setInterval: fn => { timers.push(fn); return timers.length; }, clearInterval: () => {},
    document: {body: {dataset: {page: 'public'}}, hidden: false, head: element(), createElement: element,
      getElementById: get, querySelectorAll: () => []},
    location: {href: ''}, window: {}, fetch: async () => { throw Error('Mock fetch not configured'); }});
  vm.runInContext(source('common.js'), context);
  vm.runInContext(source('routes.js'), context);
  return {context, get, timers, run: code => vm.runInContext(code, context)};
}

function readyPlanner() {
  const env = environment();
  env.run('var testPlanner = new RoutePlanner(() => ({fitBounds(){}})); testPlanner.setMapReady(true); testPlanner.setFeedAvailable(true);');
  env.get('origin').value = 'A'; env.get('destination').value = 'B';
  return env;
}

function configureRoute(env, screening = {accepted: [true], warning_ids: []}) {
  env.context.screening = screening;
  env.run(`
    var lines = [];
    var fakeRoute = {path: [{lat: 1.3, lng: 103.8}, {lat: 1.31, lng: 103.81}],
      legs: [{steps: [{navigationInstruction: {maneuver: 'STRAIGHT'}}]}]};
    var google = {maps: {importLibrary: async () => ({Route: {computeRoutes: async () => ({routes:[fakeRoute]})}}),
      Polyline: class {constructor() {lines.push(this);} setMap(map) {this.map = map;}}}};
    requestApi = async () => screening;
  `);
}

test('route controls recover after warning-feed outage', () => {
  const env = readyPlanner();
  assert.equal(env.get('routeButton').disabled, false);
  env.run('testPlanner.setFeedAvailable(false)');
  assert.equal(env.get('routeButton').disabled, true);
  env.run('testPlanner.setFeedAvailable(true)');
  assert.equal(env.get('routeButton').disabled, false);
});

test('empty endpoints do not issue paid route requests', async () => {
  const env = readyPlanner(); env.get('origin').value = ' ';
  await env.run('testPlanner.check()');
  assert.match(env.get('routeInfo').textContent, /Enter both/);
  assert.equal(env.get('origin').focused, true);
});

test('accepted route draws once and warning changes remove it', async () => {
  const env = readyPlanner(); configureRoute(env);
  await env.run('testPlanner.check()');
  assert.equal(env.run('lines.length'), 1);
  env.run("testPlanner.setWarnings([{incident_id:'new'}])");
  assert.equal(env.run('lines[0].map'), null);
});

test('server warning-version mismatch does not draw stale route', async () => {
  const env = readyPlanner(); configureRoute(env, {accepted: [true], warning_ids: ['new']});
  await env.run('testPlanner.check()');
  assert.equal(env.run('lines.length'), 0);
  assert.match(env.get('routeInfo').textContent, /Warnings changed/);
});

test('warning failure during route computation cannot re-enable button', async () => {
  const env = readyPlanner(); configureRoute(env);
  env.run('google.maps.importLibrary = async () => ({Route:{computeRoutes:() => new Promise(resolve => {globalThis.finishRoute = resolve;})}})');
  const pending = env.run('testPlanner.check()');
  await new Promise(resolve => setImmediate(resolve));
  env.run('testPlanner.setFeedAvailable(false); finishRoute({routes:[fakeRoute]})');
  await pending;
  assert.equal(env.get('routeButton').disabled, true);
  assert.equal(env.run('lines.length'), 0);
});

test('editing endpoints while route request is pending invalidates response', async () => {
  const env = readyPlanner(); configureRoute(env);
  env.run('requestApi = () => new Promise(resolve => {globalThis.finishScreen = resolve;})');
  const pending = env.run('testPlanner.check()');
  await new Promise(resolve => setImmediate(resolve));
  env.get('destination').handlers.input();
  env.run('finishScreen(screening)'); await pending;
  assert.equal(env.run('lines.length'), 0);
});

test('ferry steps are excluded before screening', async () => {
  const env = readyPlanner(); configureRoute(env, {accepted: [], warning_ids: []});
  env.run("fakeRoute.legs[0].steps[0].navigationInstruction.maneuver = 'FERRY'; requestApi = async (action, body) => {globalThis.screenedPaths = body.paths; return screening;}");
  await env.run('testPlanner.check()');
  assert.equal(env.run('screenedPaths.length'), 0);
  assert.match(env.get('routeInfo').textContent, /No suitable/);
});

test('public bootstrap retries after initial failure', async () => {
  const env = environment();
  env.run("var requests=0; requestApi=async()=>{if(++requests===1)throw Error('Offline'); return {warnings:[],map_key:''};}");
  env.run(source('public.js'));
  await new Promise(resolve => setImmediate(resolve));
  assert.match(env.get('refreshStatus').textContent, /unavailable/);
  assert.equal(env.timers.length, 1);
  await env.get('retry').onclick();
  assert.match(env.get('refreshStatus').textContent, /0 active/);
  assert.equal(env.get('connection').dataset.state, 'ready');
});

test('public alerts reflect withdrawn warnings instead of stale new-alert text', async () => {
  const env = environment();
  env.run("requestApi=async()=>({warnings:[],map_key:''})");
  env.run(source('public.js')); await new Promise(resolve => setImmediate(resolve));
  env.run("renderWarnings([{incident_id:'a',name:'Bedok',message:'Demo',published_at:'2026-01-01T00:00:00Z'}])");
  assert.match(env.get('newAlert').textContent, /New demo warning/);
  env.run('renderWarnings([])');
  assert.match(env.get('newAlert').textContent, /0 active/);
});

test('Google Maps missing-key state explains disabled route controls', () => {
  const env = environment();
  env.run("loadGoogleMaps('', () => {}, () => {})");
  assert.match(env.get('routeInfo').textContent, /unavailable/);
});

test('API distinguishes sign-in failure from expired operator session', async () => {
  const env = environment();
  env.context.fetch = async () => ({status: 401, ok: false, json: async () => ({error: 'Invalid credentials'})});
  await assert.rejects(env.run("requestApi('login', {})"), /Invalid credentials/);
  assert.equal(env.context.location.href, '');
  env.context.document.body.dataset.page = 'operator';
  await assert.rejects(env.run("requestApi('state')"), /session expired/);
  assert.equal(env.context.location.href, '/admin');
});

test('all JavaScript files parse', () => {
  for (const file of ['common.js','routes.js','operator.js','public.js','login.js']) new vm.Script(source(file), {filename:file});
});
