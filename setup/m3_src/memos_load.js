// k6 load test for the Memos REST API (Milestone 3).          >>> ADAPT <<<
// Run with:  k6 run -e PROFILE=load -e BASE_URL=http://memos:5230 -e TOKEN=... memos_load.js
// Each virtual user (VU) repeats a realistic session: list memos, create one, read it back, delete it.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter } from 'k6/metrics';

// Requests refused by the server's rate limiter (HTTP 429): counted separately, they are not crashes
const rateLimited = new Counter('rate_limited');

const BASE = __ENV.BASE_URL || 'http://memos:5230';
const TOKEN = __ENV.TOKEN;

// Load profiles: how many virtual users, for how long
const PROFILES = {
  burst:  { vus: 20, duration: '30s' },                                  // 20 users at once, no ramp-up
  smoke:  { vus: 1, duration: '30s' },                                   // does the script work at all?
  load:   { stages: [ { duration: '30s', target: 20 },                   // ramp up to the nominal load
                      { duration: '1m',  target: 20 },                   // hold
                      { duration: '15s', target: 0 } ] },                // ramp down
  stress: { stages: [ { duration: '30s', target: 100 },                  // 5x the nominal load
                      { duration: '1m',  target: 100 },
                      { duration: '15s', target: 0 } ] },
};

export const options = Object.assign({}, PROFILES[__ENV.PROFILE || 'smoke'], {
  // Service-level objectives: the test "fails" (exit code 99) if one is violated
  thresholds: {
    http_req_duration: ['p(95)<500'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
    // one sub-metric per endpoint, so that the summary reports each of them
    'http_req_duration{name:list}': ['p(95)<500'],
    'http_req_duration{name:create}': ['p(95)<500'],
    'http_req_duration{name:get}': ['p(95)<500'],
    'http_req_duration{name:delete}': ['p(95)<500'],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)'],
});

const headers = { Authorization: `Bearer ${TOKEN}`, 'Content-Type': 'application/json' };
const req = (name) => ({ headers: headers, tags: { name: name } });
const count429 = (r) => { if (r.status === 429) rateLimited.add(1); return r; };

export default function () {
  const list = count429(http.get(`${BASE}/api/memos?pageSize=20`, req('list')));
  check(list, { 'list: status 200': (r) => r.status === 200 });

  const body = JSON.stringify({ content: `k6 memo VU ${__VU} iteration ${__ITER} #k6`, visibility: 'PRIVATE' });
  const created = count429(http.post(`${BASE}/api/memos`, body, req('create')));
  const ok = check(created, { 'create: status 200': (r) => r.status === 200 });

  if (ok) {
    const name = created.json('name');
    const got = count429(http.get(`${BASE}/api/${name}`, req('get')));
    check(got, { 'get: same content': (r) => r.status === 200 && r.json('content').startsWith('k6 memo') });
    const del = count429(http.del(`${BASE}/api/${name}`, null, req('delete')));
    check(del, { 'delete: status 200': (r) => r.status === 200 });
  }
  sleep(1);   // think time between sessions
}
