# Price of Record — one-command entry points.
#   make grade   : OFFLINE re-grade from saved responses, transcripts and snapshots (no API calls). Judges start here.
#   make all     : generate -> run both suites -> fetch cited pages -> grade -> report (needs API keys in .env)
PY ?= python3
SUITE_S_PILOT = s1a-A,s1a-B,s4-A,s4-B
FLAGSHIPS = gpt-6.2-astra,claude-opus-5-5

harbor:              ## export Suite S as Revenue-Bench-style Harbor task folders (export/harbor/)
	$(PY) -m por.suite_s.export_harbor

.PHONY: harbor setup test generate snapshot pilot pilot-b pilot-s run run-b run-s baselines fetch grade report labels labels-score all readability

setup:
	$(PY) -m pip install -r requirements.txt
	-$(PY) -m playwright install chromium

test:
	$(PY) -m pytest -q tests

generate:            ## deterministic: Suite S scenarios + Suite B items from the (verified) records
	$(PY) -m por.suite_s.generate
	$(PY) -m por.suite_b.items

snapshot:            ## network: pricing pages (raw HTML + rendered text + toggles, sha256)
	$(PY) -m por.suite_b.fetch snapshot

pilot: pilot-b pilot-s fetch grade report
pilot-b:
	$(PY) -m por.suite_b.run --models $(FLAGSHIPS) --items pilot --runs 1
pilot-s:
	$(PY) -m por.suite_s.harness --models $(FLAGSHIPS) --tasks $(SUITE_S_PILOT) --trials 1

run: run-b run-s baselines
run-b:
	$(PY) -m por.suite_b.run
run-s:
	$(PY) -m por.suite_s.harness

baselines:           ## offline baselines (always-same-answer, do-nothing, reference replay)
	$(PY) -m por.suite_b.baselines
	$(PY) -m por.suite_s.harness --models baseline-noop,baseline-always-A,baseline-replay --trials 1

fetch:               ## network: every cited URL -> data/citation_cache (status after redirects + text)
	$(PY) -m por.suite_b.fetch citations --render

grade:               ## OFFLINE
	$(PY) -m por.suite_b.grade
	$(PY) -m por.suite_s.grade
	$(PY) -m por.trust
	-$(PY) -m por.labels score

report:
	$(PY) -m por.report

labels:
	$(PY) -m por.labels make
cost:                ## measured API spend from saved usage
	$(PY) -m por.cost

labels-score:
	$(PY) -m por.labels score

readability:         ## optional, descriptive only
	$(PY) -m por.suite_b.fetch readability

all: generate run fetch grade report
