from nbbuild import build, md, code

cells = [
md(r'''
# CPTE 343 – Midterm · Notebook 04
# Milestone 4 – Security and licensing (due Mar 9) · final midterm results

**Goal:** evaluate *security* (ISO/IEC 25010:2023) and *licensing* of the application, use an LLM to **triage** security findings (and check its verdicts), then compute the **final weighted score** and prepare the midterm presentation.

| Part | Method | Tool | Criteria in the plan |
|---|---|---|---|
| A | OWASP Top 10:2025, the map for all findings | — | — |
| B | Dynamic application security testing (DAST): passive baseline scan + authenticated active API scan | OWASP ZAP | SE-1 |
| C | Software composition analysis (SCA): vulnerable dependencies, SBOM, secrets, misconfigurations | Trivy | SE-2 |
| D | Static application security testing (SAST) | Semgrep (+ SonarQube from Milestone 3) | SE-3 |
| E | **LLM triage** of the SAST findings, verified by you | Ollama | (AI as security analyst) |
| F | License compliance of the code and of its dependencies | ScanCode Toolkit | LG-1, LG-2 |
| G | Final weighted scoring matrix, sensitivity analysis, report outline | Python + Excel | all |

> ⚠️ **Legal and ethical rule.** Scanners send *attacks* (SQL injection, path traversal, XSS payloads…). Run ZAP **only against your local containers** (`http://memos:5230` and the throw-away `http://memos-scan:5230` on the Docker network). Scanning a system you do not own is illegal in many countries and is a violation of the course rules. Active scans can **modify or delete data**: that is why the active scan targets a throw-away instance that is deleted afterwards.
'''),
md(r'''
## Tools for this milestone: install and verify
| Tool | Install (Docker, recommended) | Native alternative | Verify |
|---|---|---|---|
| **OWASP ZAP** | `docker pull ghcr.io/zaproxy/zaproxy:stable` | desktop app from <https://www.zaproxy.org/download/> (GUI, good for exploring by hand) | `docker run --rm ghcr.io/zaproxy/zaproxy:stable zap.sh -version` |
| **Trivy** | `docker pull aquasec/trivy:latest` | macOS `brew install trivy` · Linux: <https://trivy.dev/latest/getting-started/installation/> | `docker run --rm aquasec/trivy --version` |
| **Semgrep** | `docker pull semgrep/semgrep:latest` | `pip install semgrep` (macOS/Linux/WSL) | `docker run --rm semgrep/semgrep semgrep --version` |
| **ScanCode Toolkit** | — | `pip install scancode-toolkit-mini` (in the `softeval` environment) | `scancode --version` |
| Go and Node images (to download the dependencies' source) | `docker pull golang:1.27` · `docker pull node:24` | local Go / Node | — |

The first Trivy run downloads its vulnerability database (~80 MB) into `~/.cache/trivy`; later runs reuse it. Semgrep downloads its rules from the Semgrep Registry, so you need Internet access.
'''),
code(r'''
from course_config import *
import pandas as pd, numpy as np, requests, re, collections
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
from scoring_matrix import status, score, write_scoring_matrix
pd.set_option("display.max_colwidth", 100); pd.set_option("display.width", 220)

M4 = milestone_dir(4)
ZAP_DIR, TRIVY_DIR, SEMGREP_DIR, LIC_DIR = (M4 / d for d in ("zap", "trivy", "semgrep", "licenses"))
for d in (ZAP_DIR, TRIVY_DIR, SEMGREP_DIR, LIC_DIR):
    d.mkdir(exist_ok=True)
ZAP_DIR.chmod(0o777)            # the ZAP container runs as its own user and writes its reports here
TRIVY_CACHE = Path.home() / ".cache" / "trivy"; TRIVY_CACHE.mkdir(parents=True, exist_ok=True)
plan = json.loads(PLAN_FILE.read_text())
wait_for_http(APP_URL)

for img in ["ghcr.io/zaproxy/zaproxy:stable", "aquasec/trivy:latest", "semgrep/semgrep:latest", "golang:1.27", "node:24"]:
    present = subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode == 0
    print(("✅ " if present else "❌ docker pull ") + img)
print(("✅ " if which("scancode") else "❌ pip install scancode-toolkit-mini ") + "ScanCode")
'''),
md(r'''
---
# Part A – OWASP Top 10:2025
The [OWASP Top 10](https://owasp.org/Top10/) is the standard awareness list of web application security risks. We map every finding of every tool to one of its categories (through the **CWE** identifiers the tools report), so the report can say which risks were tested and which were found.
'''),
code(r'''
OWASP_2025 = {
    "A01": "Broken Access Control", "A02": "Security Misconfiguration", "A03": "Software Supply Chain Failures",
    "A04": "Cryptographic Failures", "A05": "Injection", "A06": "Insecure Design", "A07": "Authentication Failures",
    "A08": "Software or Data Integrity Failures", "A09": "Security Logging and Alerting Failures",
    "A10": "Mishandling of Exceptional Conditions",
}
# A (partial) CWE -> OWASP 2025 map, for the CWEs these tools report most often.  Extend it when you meet new CWEs.
CWE_TO_OWASP = {
    22: "A01", 200: "A01", 201: "A01", 284: "A01", 285: "A01", 352: "A01", 359: "A01", 639: "A01", 862: "A01", 863: "A01", 1275: "A01",
    16: "A02", 693: "A02", 1021: "A02", 1004: "A02", 614: "A02", 525: "A02", 942: "A02", 1173: "A02", 497: "A02", 565: "A02", 548: "A02", 829: "A03",
    1104: "A03", 1395: "A03", 937: "A03", 1035: "A03",
    295: "A04", 310: "A04", 319: "A04", 326: "A04", 327: "A04", 328: "A04", 330: "A04", 338: "A04", 916: "A04", 757: "A04",
    20: "A05", 74: "A05", 77: "A05", 78: "A05", 79: "A05", 89: "A05", 94: "A05", 113: "A05", 611: "A05", 643: "A05", 917: "A05", 1336: "A05",
    209: "A10", 248: "A10", 390: "A10", 391: "A10", 703: "A10", 754: "A10", 755: "A10",
    287: "A07", 288: "A07", 307: "A07", 384: "A07", 521: "A07", 613: "A07", 798: "A07", 259: "A07", 522: "A07",
    345: "A08", 502: "A08", 494: "A08", 915: "A08",
    117: "A09", 223: "A09", 532: "A09", 778: "A09",
    400: "A06", 770: "A06", 799: "A06", 840: "A06", 1188: "A02",
}
def owasp_of(cwe):
    try:
        return CWE_TO_OWASP.get(int(cwe), "unmapped")
    except (TypeError, ValueError):
        return "unmapped"
pd.Series(OWASP_2025, name="category").to_frame()
'''),
md(r'''
---
# Part B – Dynamic scanning with OWASP ZAP
ZAP acts as an attacker in the middle: it **crawls** the application, **passively** inspects every response (headers, cookies, information leaks), and, in an **active** scan, **sends attacks** to every parameter.

1. **Baseline scan** (`zap-baseline.py`): spider for 2 minutes + passive rules only. Safe, fast, unauthenticated. Run it in CI.
2. **API scan** (`zap-api-scan.py`): imports the **OpenAPI** description of the REST API (`proto/gen/openapi.yaml` in Memos) and runs the **active** rules against every operation, **authenticated** with a bearer token (environment variables `ZAP_AUTH_HEADER*`). We authenticate as a **regular (non-admin) user**. This is safer (admin-only operations cannot be damaged) and also tests **access control**: an admin-only operation that answers 200 to a regular user is a finding.

**Scan a throw-away instance, with the rate limiter off.** Our first API scan against the evaluated instance reported a *High* "SQL Injection" alert, but every flagged response was **`429 Too Many Requests`**: Memos's rate limiter (see Milestone 3, Part C) throttled the scanner, and ZAP took the different answers to its "true" and "false" payloads as evidence of injection. These were **false positives created by the test setup**. Throttling also means that most attacks were never processed, so the scan was incomplete. We therefore run the active scan against a **second instance** started with `MEMOS_RATE_LIMIT=false`. This also keeps the attack payloads (hundreds of junk memos, renamed users…) out of the instance you evaluate. Equivalent command:
```bash
docker run -d --name memos-scan --network softeval-net -p 15232:5230 -e MEMOS_RATE_LIMIT=false neosmemo/memos:26.11.3
```
Report the configuration and why. **🔧 ADAPT:** if your application has a rate limiter or a WAF, do the same (or allow-list the scanner), and always look at the **HTTP status** of the responses behind a High alert before you report it.

Equivalent command for the baseline scan:
```bash
docker run --rm --network softeval-net -v $PWD:/zap/wrk:rw ghcr.io/zaproxy/zaproxy:stable \
       zap-baseline.py -t http://memos:5230 -m 2 -J baseline.json -r baseline.html -I
```
`-I` = do not fail the command because of warnings; `-m` = spider minutes; `-J`/`-r` = JSON and HTML reports.

**🔧 ADAPT:** find the OpenAPI/Swagger document of your application (`openapi.yaml`, `swagger.json`, often served at `/api/docs` or `/swagger.json`). Without one, run `zap-full-scan.py` (crawls and attacks the web UI) instead.
'''),
code(r'''
t0 = time.time()
sh(f"docker run --rm --network {DOCKER_NETWORK} -v '{ZAP_DIR}':/zap/wrk:rw ghcr.io/zaproxy/zaproxy:stable "
   f"zap-baseline.py -t {APP_URL_INTERNAL} -m 2 -J baseline.json -r baseline.html -I", check=False, tail=12)
print(f"baseline scan: {time.time()-t0:.0f}s -> {ZAP_DIR / 'baseline.html'}")
'''),
code(r'''
# A throw-away scan target: same image, rate limiter off, its own (unnamed) data volume
SCAN, SCAN_PORT = f"{APP_CONTAINER}-scan", 15232
SCAN_URL, SCAN_URL_INTERNAL = f"http://localhost:{SCAN_PORT}", f"http://{SCAN}:{APP_PORT}"
sh(f"docker rm -f -v {SCAN}", check=False, quiet=True)
sh(f"docker run -d --name {SCAN} --network {DOCKER_NETWORK} -p {SCAN_PORT}:{APP_PORT} -e MEMOS_RATE_LIMIT=false {APP_IMAGE}")
wait_for_http(SCAN_URL)
requests.post(f"{SCAN_URL}/api/users", json={"username": TEST_USER, "password": TEST_PASSWORD}, timeout=10).raise_for_status()

# A regular user and a personal access token for the authenticated API scan
admin_h = {"Authorization": f"Bearer {memos_signin(base_url=SCAN_URL)}"}
requests.post(f"{SCAN_URL}/api/users", headers=admin_h, json={"username": "zapuser", "password": "ZapUser12345!", "role": "USER"}, timeout=10)
zap_h = {"Authorization": f"Bearer {memos_signin(base_url=SCAN_URL, user='zapuser', password='ZapUser12345!')}"}
r = requests.post(f"{SCAN_URL}/api/users/zapuser/personalAccessTokens", headers=zap_h,
                  json={"description": "ZAP API scan (Milestone 4)", "expiresInDays": 1}, timeout=10)
r.raise_for_status()
ZAP_TOKEN = r.json()["token"]
# Give the scanner some data: memos of both users
for i in range(3):
    requests.post(f"{SCAN_URL}/api/memos", headers=zap_h, json={"content": f"zap seed memo {i} #zap"}, timeout=10)
    requests.post(f"{SCAN_URL}/api/memos", headers=admin_h, json={"content": f"admin private memo {i}", "visibility": "PRIVATE"}, timeout=10)

shutil.copy(SRC_DIR / "proto" / "gen" / "openapi.yaml", ZAP_DIR / "openapi.yaml")       # 🔧 ADAPT: your API description
(ZAP_DIR / "openapi.yaml").chmod(0o666)
t0 = time.time()
sh(f"docker run --rm --network {DOCKER_NETWORK} -v '{ZAP_DIR}':/zap/wrk:rw "
   f"-e ZAP_AUTH_HEADER=Authorization -e 'ZAP_AUTH_HEADER_VALUE=Bearer {ZAP_TOKEN}' -e ZAP_AUTH_HEADER_SITE={SCAN} "
   f"ghcr.io/zaproxy/zaproxy:stable zap-api-scan.py -t /zap/wrk/openapi.yaml -f openapi -O {SCAN_URL_INTERNAL} "
   f"-J api.json -r api.html -I", check=False, tail=14)
print(f"API scan: {time.time()-t0:.0f}s -> {ZAP_DIR / 'api.html'}")
'''),
code(r'''
# Is the scanned instance still healthy after the active scan? (robustness: did the attacks break it?)
try:
    memos_signin(base_url=SCAN_URL); print("✅ the scanned instance still works: the admin can sign in")
except Exception as e:
    print("⚠️ sign-in fails after the active scan: note it as a finding (robustness / A10):", e)
r = requests.get(f"{SCAN_URL}/api/memos?pageSize=1000", headers=zap_h, timeout=30)
n_memos = len(r.json().get("memos", [])) if r.ok else "?"
print(f"memos visible to zapuser after the scan: {n_memos} (3 before the scan). If the number grew, the scanner created data: "
      "this is why active scans never run against real data")
sh(f"docker rm -f -v {SCAN}", check=False, quiet=True)     # remove the throw-away instance and its data

RISK = {0: "Informational", 1: "Low", 2: "Medium", 3: "High"}
rows = []
for scan in ["baseline", "api"]:
    for site in json.loads((ZAP_DIR / f"{scan}.json").read_text()).get("site", []):
        for a in site["alerts"]:
            rows.append({"scan": scan, "plugin": a["pluginid"], "alert": a["alert"], "risk": RISK[int(a["riskcode"])],
                         "riskcode": int(a["riskcode"]), "confidence": a["confidence"], "cwe": int(a.get("cweid") or -1),
                         "instances": int(a.get("count", len(a.get("instances", [])))),
                         "example URL": (a.get("instances") or [{}])[0].get("uri", ""),
                         "solution": re.sub("<[^>]+>", "", a.get("solution", ""))[:150]})
zap = pd.DataFrame(rows)
zap["owasp"] = zap.cwe.map(owasp_of)
zap.to_csv(ZAP_DIR / "zap_alerts.csv", index=False)
zap.sort_values(["riskcode", "instances"], ascending=False)[["scan", "alert", "risk", "confidence", "cwe", "owasp", "instances", "example URL"]]
'''),
code(r'''
zap_types = zap.groupby(["plugin", "alert"]).riskcode.max()
se1 = int((zap_types >= 2).sum())
print(pd.crosstab(zap.scan, zap.risk))
print(f"\nDistinct alert types with risk Medium or High: {se1}")
save_measurement("SE-1", se1, "OWASP ZAP baseline + authenticated API scan, distinct Medium/High alert types")
'''),
md(r'''
**Verify ZAP's alerts.** Each alert has a *confidence* (False Positive / Low / Medium / High / Confirmed). Open the HTML report, read the evidence of every Medium/High alert, and reproduce it (with `curl` or the browser's developer tools). For example, a missing *Content-Security-Policy* header is easy to confirm: `curl -sI http://localhost:5230 | grep -i content-security`. An *Application Error Disclosure* alert must be checked by looking at the response body: does it leak a stack trace, or just a generic message?
'''),
code(r'''
# Confirm one header-based alert by hand (passive findings are the easiest to verify)
headers = requests.get(APP_URL, timeout=10).headers
for h in ["Content-Security-Policy", "X-Frame-Options", "X-Content-Type-Options", "Strict-Transport-Security",
          "Cross-Origin-Resource-Policy", "Permissions-Policy"]:
    print(f"{h:30s}", headers.get(h, "— missing —"))
'''),
md(r'''
---
# Part C – Software composition analysis with Trivy
Most of the code in a modern application is **third-party**. [Trivy](https://trivy.dev) compares the components it finds against vulnerability databases (NVD, GitHub advisories, distribution trackers):
* `trivy image`: the **container image**, i.e. OS packages of the base image plus the language dependencies compiled into the binaries;
* `trivy fs`: the **source repository**: lock files (`go.mod`, `pnpm-lock.yaml`), **misconfigurations** (Dockerfile), and **secrets** (keys and passwords committed by mistake);
* an **SBOM** (Software Bill of Materials) in CycloneDX format, the inventory that regulations such as the EU Cyber Resilience Act and US Executive Order 14028 increasingly require.

Equivalent commands: `trivy image neosmemo/memos:26.11.3`, `trivy fs --scanners vuln,secret,misconfig .`, `trivy image --format cyclonedx -o sbom.json neosmemo/memos:26.11.3`
'''),
code(r'''
TRIVY = (f"docker run --rm -u $(id -u):$(id -g) -e TRIVY_CACHE_DIR=/cache -v '{TRIVY_CACHE}':/cache "
         f"-v '{TRIVY_DIR}':/out -v '{SRC_DIR}':/src:ro aquasec/trivy:latest")
t0 = time.time()
sh(f"{TRIVY} image --image-src remote --scanners vuln,secret --format json --output /out/image.json --quiet {APP_IMAGE}")
sh(f"{TRIVY} fs --scanners vuln,secret,misconfig --format json --output /out/fs.json --quiet /src")
sh(f"{TRIVY} image --image-src remote --format cyclonedx --output /out/sbom.cdx.json --quiet {APP_IMAGE}")
print(f"Trivy finished in {time.time()-t0:.0f}s")
'''),
code(r'''
vulns, secrets, misconf = [], [], []
for scan in ["image", "fs"]:
    for r in json.loads((TRIVY_DIR / f"{scan}.json").read_text()).get("Results", []):
        for v in r.get("Vulnerabilities") or []:
            vulns.append({"scan": scan, "target": r["Target"], "type": r.get("Type"), "id": v["VulnerabilityID"],
                          "package": v["PkgName"], "installed": v.get("InstalledVersion"), "fixed in": v.get("FixedVersion", ""),
                          "severity": v["Severity"], "title": (v.get("Title") or "")[:90],
                          "cwe": (v.get("CweIDs") or [""])[0]})
        for s in r.get("Secrets") or []:
            secrets.append({"scan": scan, "target": r["Target"], "rule": s["RuleID"], "severity": s["Severity"], "line": s.get("StartLine")})
        for m in r.get("Misconfigurations") or []:
            misconf.append({"target": r["Target"], "id": m["ID"], "severity": m["Severity"], "title": m["Title"], "resolution": m.get("Resolution", "")})
vul = pd.DataFrame(vulns, columns=["scan", "target", "type", "id", "package", "installed", "fixed in", "severity", "title", "cwe"])
vul.to_csv(TRIVY_DIR / "vulnerabilities.csv", index=False)
sev_order = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"]
display(pd.crosstab(vul.scan, pd.Categorical(vul.severity, sev_order), dropna=False) if len(vul) else "no vulnerabilities found")
display(vul[vul.severity.isin(["CRITICAL", "HIGH"])].drop_duplicates("id"))
print(f"Secrets found: {len(secrets)}"); display(pd.DataFrame(secrets))
print(f"Misconfigurations: {len(misconf)}"); display(pd.DataFrame(misconf))
'''),
code(r'''
sbom = json.loads((TRIVY_DIR / "sbom.cdx.json").read_text())
comps = pd.DataFrame([{"type": c.get("type"), "name": c.get("name"), "version": c.get("version"),
                       "purl type": (c.get("purl", "pkg:?/").split(":")[1].split("/")[0])} for c in sbom.get("components", [])])
print(f"SBOM: {len(comps)} components ({sbom.get('specVersion') and 'CycloneDX ' + sbom['specVersion']})")
display(comps["purl type"].value_counts().to_frame("components"))
se2 = int(vul[vul.severity.isin(["CRITICAL", "HIGH"])].id.nunique()) if len(vul) else 0
save_measurement("SE-2", se2, "Trivy image + repository, distinct HIGH/CRITICAL CVEs")
'''),
md(r'''
**Interpreting SCA results.** A CVE in a dependency is a *potential* vulnerability: is the vulnerable function actually **reachable** from the application? Is a **fixed version** available (then the recommendation is simply "upgrade")? CVEs in the base image's OS packages are often fixed by rebuilding on a newer base image. Count unique CVE identifiers, not rows: the same CVE can appear in several targets.
'''),
md(r'''
---
# Part D – Static application security testing with Semgrep
[Semgrep](https://semgrep.dev) matches code against **rules** written as code patterns. We use free community rule packs: `p/default`, `p/owasp-top-ten`, `p/secrets`, plus the language packs. Every result carries a severity (`ERROR` > `WARNING` > `INFO`) and metadata with the CWE and OWASP category.

Equivalent command: `semgrep scan --config p/default --config p/owasp-top-ten --json -o semgrep.json .`
'''),
code(r'''
CONFIGS = ["p/default", "p/owasp-top-ten", "p/secrets", "p/golang", "p/typescript", "p/react"]   # 🔧 ADAPT: your languages
t0 = time.time()
sh(f"docker run --rm -v '{SRC_DIR}':/src:ro semgrep/semgrep:latest semgrep scan "
   + " ".join(f"--config {c}" for c in CONFIGS) +
   f" --metrics=off --json --quiet --exclude 'proto/gen' --exclude '*_test.go' /src > '{SEMGREP_DIR / 'semgrep.json'}'",
   check=False, quiet=True)
sg_raw = json.loads((SEMGREP_DIR / "semgrep.json").read_text())
print(f"Semgrep: {len(sg_raw['results'])} findings, {len(sg_raw.get('errors', []))} errors, {time.time()-t0:.0f}s")

def first(x):
    return (x[0] if isinstance(x, list) and x else x) or ""
sg = pd.DataFrame([{"rule": r["check_id"].split(".")[-1], "rule id": r["check_id"], "severity": r["extra"]["severity"],
                    "file": r["path"].removeprefix("/src/"), "line": r["start"]["line"],
                    "message": r["extra"]["message"][:160],
                    "cwe": re.findall(r"CWE-(\d+)", str(first(r["extra"].get("metadata", {}).get("cwe"))))[:1],
                    "semgrep owasp": "; ".join(o for o in (r["extra"].get("metadata", {}).get("owasp") or []) if "2025" in o or "2021" in o)}
                   for r in sg_raw["results"]],
                  columns=["rule", "rule id", "severity", "file", "line", "message", "cwe", "semgrep owasp"])
sg["cwe"] = sg.cwe.map(lambda c: int(c[0]) if len(c) else -1)
sg["owasp"] = sg.cwe.map(owasp_of)
sg.to_csv(SEMGREP_DIR / "semgrep_findings.csv", index=False)
display(sg.groupby(["severity", "rule"]).size().rename("findings").to_frame())
sg
'''),
code(r'''
sonar = json.loads((milestone_dir(3) / "sonar_measures.json").read_text())     # from Milestone 3
sonar_vulns = int(sonar.get("vulnerabilities") or 0)
sg_errors = int((sg.severity == "ERROR").sum())
print(f"Semgrep ERROR findings: {sg_errors};  SonarQube vulnerabilities (Milestone 3): {sonar_vulns}")
save_measurement("SE-3", sg_errors + sonar_vulns, f"Semgrep ERROR ({sg_errors}) + SonarQube vulnerabilities ({sonar_vulns}), before triage")
'''),
md(r'''
---
# Part E – LLM triage of the static findings
SAST tools produce many **false positives**. Triage (deciding which findings are real and how urgent) is time-consuming, and LLMs are increasingly used for it. We give the model each finding **with its surrounding code** and ask for a verdict, a CWE, an OWASP category, and a fix. Then **you** triage the same findings and we measure agreement.

Findings to triage (at most 15): **one finding per rule**, most severe rules first, from Semgrep plus the SonarQube *security* issues from Milestone 3. Taking the first 15 rows would give 15 copies of the most frequent rule; sampling one per rule covers more kinds of weakness.
'''),
code(r'''
sonar_iss = pd.read_csv(milestone_dir(3) / "sonar_issues.csv")
sonar_sec = sonar_iss[sonar_iss.quality.fillna("").str.contains("SECURITY")].dropna(subset=["line"])
SEV_ORDER = {"ERROR": 0, "CRITICAL": 0, "BLOCKER": 0, "HIGH": 0, "WARNING": 1, "MAJOR": 1, "MEDIUM": 1}
to_triage = (pd.concat([
    sg.assign(tool="Semgrep")[["tool", "rule", "file", "line", "message", "severity"]],
    sonar_sec.assign(tool="SonarQube", severity=sonar_sec["impact severity"])[["tool", "rule", "file", "line", "message", "severity"]],
], ignore_index=True)
    .assign(order=lambda d: d.severity.astype(str).str.upper().map(SEV_ORDER).fillna(2))
    .sort_values(["order", "tool"]).drop_duplicates("rule").head(15).drop(columns="order").reset_index(drop=True))
to_triage["line"] = to_triage.line.astype(int)

triage_schema = {"type": "object", "properties": {
    "verdict": {"type": "string", "enum": ["true positive", "false positive", "needs more context"]},
    "exploitability": {"type": "string", "enum": ["high", "medium", "low", "none"]},
    "cwe": {"type": "string"}, "owasp_2025": {"type": "string"},
    "reasoning": {"type": "string"}, "fix": {"type": "string"}},
    "required": ["verdict", "exploitability", "cwe", "owasp_2025", "reasoning", "fix"]}
owasp_list = "; ".join(f"{k} {v}" for k, v in OWASP_2025.items())

def code_context(path, line, n=15):
    lines = (SRC_DIR / path).read_text(errors="ignore").splitlines()
    a, b = max(0, line - 1 - n), min(len(lines), line + n)
    return "\n".join(f"{'>>' if i + 1 == line else '  '}{i + 1:5d}| {lines[i]}" for i in range(a, b))

out_rows = []
for f in to_triage.to_dict("records"):
    prompt = f"""You are an application security engineer triaging static-analysis findings for {APP_NAME}
({APP_DESCRIPTION} It is self-hosted and usually exposed to the Internet).

Tool: {f['tool']}   Rule: {f['rule']}
Finding: {f['message']}
File: {f['file']}, line {f['line']} (marked with >>):
{code_context(f['file'], f['line'])}

Decide whether this is a true positive (a real weakness in this context), a false positive, or needs more context.
Rate the exploitability, give the most specific CWE (e.g. CWE-79) and the OWASP Top 10:2025 category
({owasp_list}), explain your reasoning in 2-3 sentences, and propose a concrete fix."""
    t = ask_llm(prompt, schema=triage_schema, num_ctx=8192, purpose=f"M4 triage {f['tool']} {f['rule']}")
    out_rows.append({**f, **{f"llm {k}": v for k, v in t.items()}})
triage = pd.DataFrame(out_rows)
triage.to_csv(SEMGREP_DIR / "llm_triage.csv", index=False)
triage[["tool", "rule", "file", "line", "llm verdict", "llm exploitability", "llm cwe", "llm owasp_2025", "llm reasoning"]]
'''),
code(r'''
# Your triage: fill human_verdict (true positive / false positive / needs more context) in the CSV, then re-run.
tfile = SEMGREP_DIR / "triage_verification.csv"
if not tfile.exists():
    triage.assign(human_verdict="", notes="").to_csv(tfile, index=False)
    print("Verification template:", tfile)
tv = pd.read_csv(tfile)
done = tv.human_verdict.notna() & (tv.human_verdict.astype(str).str.strip() != "")
if done.any():
    from sklearn.metrics import cohen_kappa_score
    a, b = tv.loc[done, "human_verdict"], tv.loc[done, "llm verdict"]
    print(f"{done.sum()} findings triaged by you: agreement {(a == b).mean():.0%}, Cohen's kappa {cohen_kappa_score(a, b):.2f}")
    display(pd.crosstab(a, b, rownames=["you"], colnames=["LLM"]))
else:
    print("No human verdicts yet. Triage the findings yourself (read the code!) and fill human_verdict in", tfile)
# A check that needs no human: is the LLM's CWE consistent with its own OWASP category under our map?
tv["llm cwe → owasp (our map)"] = tv["llm cwe"].astype(str).str.extract(r"(\d+)", expand=False).map(owasp_of)
tv["consistent"] = [str(o).startswith(m) for o, m in zip(tv["llm owasp_2025"], tv["llm cwe → owasp (our map)"])]
print(f"LLM CWE and OWASP category consistent in {tv.consistent.mean():.0%} of the findings "
      "(unmapped CWEs count as inconsistent: look each one up at https://cwe.mitre.org - models invent CWE numbers)")
tv[["rule", "llm cwe", "llm owasp_2025", "llm cwe → owasp (our map)", "consistent"]]
'''),
md(r'''
**For your report:** How often did the LLM call a finding a true positive? Does it simply agree with the tool (*automation bias* in reverse)? Are its CWE/OWASP labels correct? Are its fixes correct and complete? Would you accept its *false positive* verdicts without reading the code? (Dismissing a real vulnerability is far more costly than re-checking a false alarm.)

### OWASP Top 10 coverage of all tools
'''),
code(r'''
cov = pd.DataFrame(0, index=[f"{k} {v}" for k, v in OWASP_2025.items()] + ["unmapped"], columns=["ZAP", "Trivy", "Semgrep"])
def add(tool, cats):
    for c in cats:
        key = next((i for i in cov.index if i.startswith(c)), "unmapped")
        cov.loc[key, tool] += 1
add("ZAP", zap.drop_duplicates(["plugin"]).owasp)
add("Trivy", ["A03"] * (vul.id.nunique() if len(vul) else 0))     # vulnerable components are a supply-chain risk
add("Semgrep", sg.owasp)
cov["total"] = cov.sum(axis=1)
cov.to_csv(M4 / "owasp_coverage.csv")
cov
'''),
md(r'''
Categories with **0 findings are not proof of absence**: they may simply be outside what the tools can test (e.g., *A06 Insecure Design*, *A09 Logging and Alerting Failures*). Say so, and list the **manual checks** you did, for example: Is public sign-up enabled by default (the sign-in page shows *Sign up*)? Is there a password policy? Rate limiting on sign-in? Are access tokens revocable? These come from the Milestone 3 API tests (`test_api_private_memo_hidden_from_other_users`) and from reading the documentation.
'''),
code(r'''
# Example of a manual, documented check: can anyone create an account on a fresh instance?
r = requests.post(f"{APP_URL}/api/users", json={"username": "selfsignup", "password": "Selfsignup12345!"}, timeout=10)
print("Unauthenticated sign-up ->", r.status_code, r.text[:120])
if r.ok:
    print("⚠️ Anyone who can reach the instance can register. Check the setting that disables it and recommend it in the report.")
    requests.delete(f"{APP_URL}/api/{r.json()['name']}", headers={"Authorization": f"Bearer {memos_signin()}"}, timeout=10)
'''),
md(r'''
---
# Part F – License compliance with ScanCode Toolkit
Before an organization adopts (or redistributes) open-source software, it must know its **license obligations**:
* **Permissive** (MIT, BSD, Apache-2.0): keep the copyright and license notices; Apache-2.0 adds a patent grant and NOTICE file.
* **Weak copyleft** (MPL-2.0, LGPL, EPL): modified files of *that component* must stay open; usually compatible with a permissive project if the component is kept separate.
* **Strong copyleft** (GPL, AGPL): the whole combined work may have to be distributed under the GPL; **AGPL** extends this to software offered over a network. This is critical for a self-hosted web app.
* **Unknown / no license**: legally, *all rights reserved*, so it cannot be used without permission.

[ScanCode](https://github.com/aboutcode-org/scancode-toolkit) detects licenses and copyrights **in the files themselves** (not just the declared metadata), with a match score. We scan (1) the application's own source code, and (2) the source of its **dependencies**: Go modules are downloaded with `go mod vendor` in a `golang` container, npm packages with `pnpm install --prod` in a `node` container. ScanCode then reads their license files and package manifests.

Equivalent command for (1): `scancode -l -c -p -i --classify --summary --license-clarity-score --license-references -n 8 --json-pp scan.json evaluation/target/memos`
'''),
code(r'''
NPROC = max(2, (os.cpu_count() or 4) - 2)
t0 = time.time()
sh(f"scancode -l -c -p -i --classify --summary --license-clarity-score --license-references -n {NPROC} "
   f"--timeout 120 --ignore '*/node_modules/*' --json-pp '{LIC_DIR / 'scancode_source.json'}' '{SRC_DIR}'", tail=4)
print(f"ScanCode (source) took {time.time()-t0:.0f}s")
src_scan = json.loads((LIC_DIR / "scancode_source.json").read_text())
summ = src_scan["summary"]
print("Declared license :", summ["declared_license_expression"])
print("Declared holder  :", summ.get("declared_holder"))
print("Clarity score    :", summ["license_clarity_score"])
print("Other licenses   :", [(x["value"], x["count"]) for x in summ.get("other_license_expressions", [])])
save_measurement("LG-2", summ["license_clarity_score"]["score"], "ScanCode license clarity score of the source tree")
'''),
code(r'''
# Files whose detected license differs from the project license: copied third-party code? Different terms?
declared = (summ["declared_license_expression"] or "").lower()
other = [{"file": f["path"].split("/", 1)[-1], "license": f["detected_license_expression"],
          "spdx": f.get("detected_license_expression_spdx"), "copyrights": "; ".join(c["copyright"] for c in f.get("copyrights", []))[:80]}
         for f in src_scan["files"] if f.get("detected_license_expression") and f["detected_license_expression"].lower() != declared]
pd.DataFrame(other)
'''),
code(r'''
# Download the dependencies' source code (in containers, so you need neither Go nor pnpm installed)
DEPS = LIC_DIR / "deps"; (DEPS / "web").mkdir(parents=True, exist_ok=True)
for f in ["package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml"]:          # 🔧 ADAPT: your manifests
    shutil.copy(SRC_DIR / "web" / f, DEPS / "web" / f)
t0 = time.time()
if not (DEPS / "go-vendor" / "modules.txt").exists():
    sh(f"docker run --rm -u $(id -u):$(id -g) -e GOFLAGS=-mod=mod -e GOCACHE=/tmp/gocache -e GOPATH=/tmp/gopath "
       f"-v '{SRC_DIR}':/src:ro -v '{DEPS}':/out -w /src golang:1.27 go mod vendor -o /out/go-vendor", tail=2)
if not (DEPS / "web" / "node_modules").exists():
    sh(f"docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e COREPACK_ENABLE_DOWNLOAD_PROMPT=0 -v '{DEPS / 'web'}':/web -w /web "
       f"node:24 sh -c 'corepack pnpm install --prod --ignore-scripts --frozen-lockfile'", tail=3)
print(f"dependencies downloaded in {time.time()-t0:.0f}s")

# Copy only license files and package manifests into a small folder: scanning all dependency code would take far longer
STAGE = DEPS / "stage"
shutil.rmtree(STAGE, ignore_errors=True)
pat = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE)", re.I)
n = 0
for root, eco in [(DEPS / "go-vendor", "go"), (DEPS / "web" / "node_modules" / ".pnpm", "npm")]:
    for p in root.rglob("*"):
        if p.is_file() and not p.is_symlink() and (pat.match(p.name) or (eco == "npm" and p.name == "package.json")):
            t = STAGE / eco / p.relative_to(root); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, t); n += 1
print(f"staged {n} license files and manifests")
t0 = time.time()
sh(f"scancode -l -p --license-references -n {NPROC} --timeout 120 --json-pp '{LIC_DIR / 'scancode_deps.json'}' '{STAGE}'", tail=3)
print(f"ScanCode (dependencies) took {time.time()-t0:.0f}s")
'''),
code(r'''
dep_scan = json.loads((LIC_DIR / "scancode_deps.json").read_text())
category = {r["key"]: r["category"] for r in dep_scan["license_references"]}
spdx_to_key = {}
for r in dep_scan["license_references"]:
    if r.get("spdx_license_key"): spdx_to_key[r["spdx_license_key"].lower()] = r["key"]

def categories_of(expr):
    keys = re.findall(r"[A-Za-z0-9.+\-_]+", expr or "")
    cats = {category.get(k) or category.get(spdx_to_key.get(k.lower(), ""), None) for k in keys
            if k.lower() not in ("and", "or", "with")}
    return sorted(c for c in cats if c)

deps = {}
# Go modules: one license file per module directory (vendor/<module path>/LICENSE)
modules = [l.split()[1] for l in (DEPS / "go-vendor" / "modules.txt").read_text().splitlines() if l.startswith("# ")]
for f in dep_scan["files"]:
    path = f["path"].split("/", 1)[-1]
    if path.startswith("go/") and f.get("detected_license_expression"):
        d = path[3:].rsplit("/", 1)[0]
        mod = max((m for m in modules if d == m or d.startswith(m + "/")), key=len, default=d)
        e = deps.setdefault(("go", mod), set()); e.add(f["detected_license_expression"])
# npm packages: the license declared in package.json (and detected in LICENSE files)
for p in dep_scan["packages"]:
    if p["type"] == "npm" and p.get("name"):
        name = f"{p['namespace']}/{p['name']}" if p.get("namespace") else p["name"]
        e = deps.setdefault(("npm", f"{name}@{p.get('version')}"), set())
        if p.get("declared_license_expression"): e.add(p["declared_license_expression"])
for mod in modules:                                    # Go modules without any license file
    deps.setdefault(("go", mod), set())

dep_df = pd.DataFrame([{"ecosystem": eco, "dependency": name, "licenses": " AND ".join(sorted(lic)) or "NONE FOUND"}
                       for (eco, name), lic in deps.items()])
dep_df["categories"] = dep_df.licenses.map(lambda x: ", ".join(categories_of(x)) or "Unknown")
REVIEW = ("Copyleft", "Copyleft Limited", "Free Restricted", "Proprietary Free", "Commercial", "Source-available",
          "Unstated License", "Unknown", "Patent License", "CLA")
dep_df["needs review"] = dep_df.categories.map(lambda c: any(r in c for r in REVIEW))
dep_df.to_csv(LIC_DIR / "dependency_licenses.csv", index=False)
print(f"{len(dep_df)} dependencies ({(dep_df.ecosystem == 'go').sum()} Go modules, {(dep_df.ecosystem == 'npm').sum()} npm packages)")
display(dep_df.categories.str.split(", ").explode().value_counts().to_frame("dependencies"))
dep_df[dep_df["needs review"]].sort_values(["categories", "dependency"])
'''),
code(r'''
lg1 = int(dep_df["needs review"].sum())
save_measurement("LG-1", lg1, "ScanCode: dependencies with copyleft, restricted, unstated or unknown licenses")
'''),
md(r'''
**Analysing the flagged dependencies (in the report).** For each one: which license exactly? Is it a **dual license** where you can choose the permissive option (`MIT OR GPL-2.0` is fine)? Is it a weak copyleft (MPL-2.0) used unmodified, which is usually compatible with an MIT project? Is it only a **build or test dependency** that is not distributed? "Unknown" often means the license file has an unusual name: look at the package's repository. Write a short **compatibility verdict** for the project's declared license (MIT for Memos).

### AI check: ask the LLM to explain the obligations, then verify against ScanCode
'''),
code(r'''
flag_lic = sorted(set(dep_df.loc[dep_df["needs review"] & (dep_df.licenses != "NONE FOUND"), "licenses"]))[:8]
lic_schema = {"type": "object", "properties": {"licenses": {"type": "array", "items": {"type": "object", "properties": {
    "license": {"type": "string"}, "category": {"type": "string", "enum": ["Permissive", "Weak copyleft", "Strong copyleft", "Network copyleft", "Public domain", "Other/unknown"]},
    "compatible_with_project": {"type": "boolean"}, "obligations": {"type": "string"}},
    "required": ["license", "category", "compatible_with_project", "obligations"]}}}, "required": ["licenses"]}
ans = ask_llm(f"""The project {APP_NAME} is distributed under the {APP_LICENSE_DECLARED} license as a compiled Go binary
with an embedded web front end, and is typically self-hosted. For each of these dependency licenses (ScanCode license
expressions), give its category, whether it is compatible with distributing the project under {APP_LICENSE_DECLARED},
and the main obligations in one sentence: {flag_lic}""", schema=lic_schema, purpose="M4 license obligations")
llm_lic = pd.DataFrame(ans["licenses"])
# Compare with ScanCode's own category for the same expression
llm_lic["ScanCode category"] = llm_lic.license.map(lambda l: ", ".join(categories_of(l)) or "?")
llm_lic["LLM says permissive, ScanCode does not"] = (llm_lic.category == "Permissive") & \
    llm_lic["ScanCode category"].str.contains("Copyleft|Restricted|Proprietary|Commercial|Unstated|Unknown")
print(f"{llm_lic['LLM says permissive, ScanCode does not'].sum()} of {len(llm_lic)} licenses: the LLM is more optimistic than ScanCode")
llm_lic
'''),
md(r'''
Check every row against the license text (<https://spdx.org/licenses/>) or ScanCode LicenseDB (<https://scancode-licensedb.aboutcode.org/>). **LLM answers about licenses are not legal advice**, and models sometimes confuse versions (GPL-2.0-only vs GPL-2.0-or-later) and exceptions (e.g., the *Classpath exception*). Note every disagreement with ScanCode's category in the report.
'''),
md(r'''
---
# Part G – Final results of the midterm evaluation
All criteria of the plan are now measured. We compute the **weighted score**, check how **sensitive** it is to the weights, write the final **Excel scoring matrix**, and produce an **outline of the report and the presentation**.
'''),
code(r'''
meas = load_measurements()
st = status(plan, meas)
missing = st[st["raw value"].isna()]
if len(missing):
    print("⚠️ criteria without a measurement:", list(missing.id))
placeholder = [k for k, v in meas.items() if "PLACEHOLDER" in v.get("source", "")]
if placeholder:
    print("⚠️ criteria computed from PLACEHOLDER data (replace before submitting):", placeholder)
total = st.weighted.sum()
measured_w = st.loc[st.score.notna(), "weight"].sum()
overall = total / measured_w
print(f"\nWeighted score: {overall:.2f} / 5  ({overall / 5:.0%})   [measured weight {measured_w:.0%}]")
display(st)
'''),
code(r'''
by_char = (st.dropna(subset=["score"]).assign(ws=lambda d: d.score * d.weight)
           .groupby("characteristic").agg(weight=("weight", "sum"), ws=("ws", "sum")))
by_char["score (1-5)"] = by_char.ws / by_char.weight
by_char = by_char.drop(columns="ws").sort_values("score (1-5)")
fig, ax = plt.subplots(1, 2, figsize=(15, 5))
colors = ["#C44E52" if s < 2.5 else "#DD8452" if s < 3.5 else "#55A868" for s in by_char["score (1-5)"]]
ax[0].barh(by_char.index, by_char["score (1-5)"], color=colors); ax[0].set_xlim(0, 5); ax[0].axvline(3, ls="--", c="gray")
ax[0].set_title(f"{APP_NAME} {APP_VERSION}: score per characteristic (overall {overall:.2f}/5)")
s2 = st.dropna(subset=["score"]).sort_values("score")
ax[1].barh(s2.id + " " + s2.criterion.str[:28], s2.score, color=["#C44E52" if s <= 2 else "#DD8452" if s == 3 else "#55A868" for s in s2.score])
ax[1].set_xlim(0, 5); ax[1].set_title("Score per criterion")
plt.tight_layout(); plt.savefig(RESULTS_DIR / "final_scores.png", dpi=150); plt.show()
by_char.round(2)
'''),
md(r'''
### Sensitivity analysis
How much does the overall score depend on the AHP weights? We increase and decrease each characteristic's weight by **20 %** (renormalizing the others) and record the overall score. A **robust** conclusion does not change its interpretation under such variations.
'''),
code(r'''
def overall_with(char_factor):
    d = st.dropna(subset=["score"]).copy()
    d["w"] = d.weight * d.characteristic.map(lambda c: char_factor.get(c, 1.0))
    return (d.score * d.w).sum() / d.w.sum()
sens = []
for ch in by_char.index:
    sens.append({"characteristic": ch, "−20 %": overall_with({ch: 0.8}), "baseline": overall, "+20 %": overall_with({ch: 1.2})})
sens = pd.DataFrame(sens).set_index("characteristic")
sens["range"] = (sens["+20 %"] - sens["−20 %"]).abs()
print(f"Overall score varies between {sens[['−20 %', '+20 %']].min().min():.2f} and {sens[['−20 %', '+20 %']].max().max():.2f}")
sens.sort_values("range", ascending=False).round(3)
'''),
code(r'''
matrix = write_scoring_matrix(RESULTS_DIR / "scoring_matrix_final.xlsx", plan, meas)
print("Final scoring matrix:", matrix)

strengths = st[st.score >= 4].sort_values("weighted", ascending=False)
weak = st[st.score <= 2].sort_values("weight", ascending=False)
env = json.loads((RESULTS_DIR / "environment.json").read_text())
llm_calls = [json.loads(l) for l in LLM_LOG.read_text().splitlines()] if LLM_LOG.exists() else []
uses = collections.Counter(" ".join(c["purpose"].split()[:3]) for c in llm_calls)   # e.g. "M2 heuristic evaluation"
lines = [f"# Midterm evaluation of {APP_NAME} {APP_VERSION} - report outline", "",
         f"*Commit {env['application']['commit'][:12]}, evaluated {env['date'][:10]}. Overall weighted score: "
         f"**{overall:.2f} / 5 ({overall / 5:.0%})**.*", "",
         "## 1. Application and context of use (Milestone 1)", "- Personas: " + "; ".join(p["name"] for p in plan["personas"]),
         "- Key tasks: " + "; ".join(t["task"] for t in plan["tasks"]), "",
         "## 2. Evaluation plan", f"- {len(plan['criteria'])} criteria over {len(plan['groups'])} characteristics; AHP CR = {plan['ahp']['CR']:.3f}", "",
         "## 3. Results per characteristic", "| Characteristic | Weight | Score (1-5) |", "|---|---|---|"]
lines += [f"| {c} | {r.weight:.2f} | {r['score (1-5)']:.2f} |" for c, r in by_char.iterrows()]
lines += ["", "## 4. Strengths"] + [f"- **{r.id} {r.criterion}**: {r['raw value']} {r.unit} (score {r.score:.0f})" for _, r in strengths.iterrows()]
lines += ["", "## 5. Weaknesses and recommendations"] + [f"- **{r.id} {r.criterion}**: {r['raw value']} {r.unit} (score {r.score:.0f}) → recommendation: …" for _, r in weak.iterrows()]
lines += ["", "## 6. Sensitivity", f"- Overall score range under ±20 % weight changes: {sens[['−20 %', '+20 %']].min().min():.2f}–{sens[['−20 %', '+20 %']].max().max():.2f}",
          "", "## 7. Use of AI (required by the course AI policy)", f"- {len(llm_calls)} local LLM calls ({TEXT_MODEL}, {VISION_MODEL}) via Ollama, logged in evaluation/logs/llm_calls.jsonl:"]
lines += [f"  - {k}: {v} calls" for k, v in uses.most_common()]
lines += ["- For each use: what the AI produced, how you verified it, what you accepted/rejected.", "",
          "## 8. Threats to validity", "- Single local machine; small data set; placeholder data (if any) replaced; tool false positives/negatives.", "",
          "## Presentation (10 min)", "1. App and context (1 min)  2. Plan and weights (1 min)  3. Usability and accessibility (2 min)",
          "4. Reliability, performance, maintainability (2 min)  5. Security and licensing (2 min)  6. Final score, sensitivity, recommendations (1.5 min)  7. What AI did well and badly (0.5 min)"]
if placeholder:
    lines.insert(3, f"> ⚠️ Criteria {placeholder} still use PLACEHOLDER data.\n")
(RESULTS_DIR / "midterm_report_outline.md").write_text("\n".join(lines))
display(Markdown("\n".join(lines)))
'''),
md(r'''
## ✅ Milestone 4 deliverables checklist (and midterm completion)
- [ ] ZAP: baseline and authenticated API scan reports; Medium/High alerts verified by hand → SE-1
- [ ] Trivy: HIGH/CRITICAL CVEs with fixed versions, secrets, misconfigurations, the SBOM → SE-2
- [ ] Semgrep (+ SonarQube vulnerabilities) → SE-3; the LLM triage and **your** triage, with agreement
- [ ] OWASP Top 10:2025 coverage table, plus the manual checks for the categories tools cannot test
- [ ] ScanCode: declared license, clarity score, files with other licenses → LG-2; dependency licenses, flagged ones analysed → LG-1; LLM license explanations checked
- [ ] **Final scoring matrix** (`scoring_matrix_final.xlsx`), score per characteristic, sensitivity analysis
- [ ] Final report built from `midterm_report_outline.md`: strengths, weaknesses, **prioritized recommendations**, threats to validity, AI usage
- [ ] Midterm presentation (week of March 9)
- [ ] The throw-away scan instance `memos-scan` was removed (`docker ps -a`)

### 🔧 Applying this notebook to your application
1. ZAP: point `-t` to your container; find the OpenAPI document of your app, or use `zap-full-scan.py`.
2. Trivy: your image; your repository.
3. Semgrep: the rule packs for your languages (`p/python`, `p/java`, `p/php`, `p/javascript`…).
4. ScanCode: the commands that download your dependencies (`pip download`, `mvn dependency:copy-dependencies`, `composer install`, `npm ci --omit=dev`…).
5. Replace every placeholder measurement, re-run notebooks 02–04, and check that the final matrix has no empty raw values.
'''),
]

build("04_Milestone4_Security_and_Licensing.ipynb", cells)
