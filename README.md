Ticket Scanner and Verification System

A Python-based event ticket scanner backend, verification pipeline, and live monitor interface. This system provides security verification, ticket data validation, interactive CLI and GUI execution workflows, and suspicious activity detection.

Project Architecture and Component Blueprint

ticket-scanner/
models.py             Domain models, Enums (Status, Category)
config.py             Rule configuration (access control, time windows, capacity)
validator.py          Data ingestion engine and strict CSV structural validator
scanner.py            Central scanning transactional logic and business rules
detector.py           Fraud prevention, anomaly detection, and pattern matching
session.py            Disk persistence layers for main database and batch runs
reports.py            Analysis utilities, performance comparison, and historical auditing
replay.py             Historical event replayer and sequential timeline debugger
ui.py                 Live monitoring dashboard built with Tkinter
stress_test.py        Automated validation suite (throughput, scale, bounds)

Core Component Deep-Dive

1. Ingestion Engine (validator.py)
Responsible for reading raw database exports and ensuring structural correctness before execution begins.

* Structural Checkpoints: Ensures the presence of code, category, and status. Strips trailing and leading padding and handles corrupted entries.
* Format Assurance: Enforces code structures via Regular Expressions. Invalid formats or exponential-notation corruptions are isolated immediately.
* Data Integrity Rules: Rejects ingestion if duplicate primary keys (code) are located or unrecognized structural parameters occur.

2. Transaction Pipeline (scanner.py)
Executes transactional state logic over ticket scans. It acts as the gatekeeper for event zones.

* Regex Fallback: Evaluates inbound values against patterns. If the runtime sequence receives non-standard values, it acts as an early boundary layer.
* State Machines: Validates entries across four lifecycles: VALID, USED, EXPIRED, and UNKNOWN.
* Dynamic Business Policies: Connects directly with operational rules:
* Access Control: Evaluates zone permissions based on user ticket category.
* Temporal Windows: Blocks entry if attempted outside authorized hours.
* Volumetric Limits: Enforces hard capacity cutoffs per sector.



3. Threat Intelligence Hub (detector.py)
A state-tracking detection matrix analyzing scan histories in real time to neutralize social engineering and hardware compromises.

* Failure Windowing: Tracks transaction failure frequencies across moving chronological windows (e.g., 3 or more failures within 5 minutes).
* Brute-Force Detection: Flags continuous submission of identical failed values to stop hardware loops.
* Probing / Guessing Matchers: Group-identifies sequences that share structured character prefixes (4 or more characters). This uncovers sequencing attacks or algorithmic generation attempts.

4. Persistence and Auditing (session.py, replay.py, reports.py)
Provides deterministic logging, metrics tracking, and ledger verification.

* JSON Transaction Ledger: Commits atomic session snapshots to disk (scan_session.json) containing timestamps, input data, clear decisions, and structured failure contexts.
* Run Isolate Framework: Manages multiple entry-point databases simultaneously via a hidden runtime pointer context (.active_run).
* Visual Timelines: Allows auditors to execute step-through execution replays to visually trace sector capacities and acceptance velocities.
* Differential Comparisons: Compares distinct session histories side-by-side to track variations in throughput metrics, acceptance ratios, and risk indicators.

5. Unified Operator Interface (ui.py)
A comprehensive live monitoring dashboard built using Tkinter for real-time ticket scanning operations.

* Live Counter Tracking: Aggregates transaction volumes, accepted/rejected totals, and unique items on a 1000ms refresh cycle.
* Visual Color Ledgers: Highlights approved passes in light emerald and failures in light crimson.
* Category Breakdown Matrix: Provides dynamic cross-tabulations detailing operational flow per ticket sector.

---

Getting Started

Installation and Prerequisites
The system relies on the Python standard library alongside pandas for handling tabular ticket data. Ensure your environment matches:

python --version
pip install pandas

Ingesting Your Database
Prepare a ticket database CSV matching the required format structure:

code,category,status
111122223333,VIP,VALID
444455556666,GENERAL,USED
777788889999,STAFF,EXPIRED

---

Operational Guide

1. Interactive Scanning (CLI Mode)
To launch the interactive transaction processor through your terminal, pass your ticket database and system parameters to the initialization workflow inside scanner.py:

import pandas as pd
from validator import validate_csv
from scanner import interactive_scanning_mode

df = validate_csv("tickets.csv")
session_history = interactive_scanning_mode(df, "tickets.csv")

Runtime Commands:

* Type undo to quickly roll back the last accepted ticket transaction if an operator mistake occurs.
* Type exit to cleanly persist the modified states back to your CSV ledger.

2. Dashboard Monitoring (GUI Mode)
To spin up the automated tracking console alongside real-time security warnings, hook your registry data into the Tkinter window loop:

from validator import validate_csv
from ui import launch_ui

df = validate_csv("tickets.csv")
launch_ui(df)

3. Auditing Historical Logs
To search inside historical ledger dumps or evaluate operational variances between events, invoke the analysis functions:

from reports import lookup_code, compare_runs
from replay import replay_session

lookup_code("111122223333")
replay_session("run_day_1_backup", step=True)
compare_runs("morning_shift", "evening_shift")

---

Performance and Test Verification Suite

The codebase features an intensive validation test suite (stress_test.py) that tests scale boundaries, throughput capabilities, and sliding-window logic.

To execute the compliance checks:

python stress_test.py
pytest stress_test.py -v

Architectural Quality Metrics
The verification suite enforces explicit performance and behavioral thresholds:

* Ingestion Scaling: Validates processing pipelines over large file boundaries (50,000 or more active database records) in under 5.0s.
* Throughput Capacity: Confirms transaction evaluation delays stay below limits under massive bulk batch conditions (5,000 scans executed concurrently).
* Intelligence Latency: Assures pattern analysis engines maintain immediate responsiveness (under 1.0s) when mining thousands of logs for complex security threat signatures.
* Deterministic Safety: Verifies that successful ticket operations do not cause false flags within the failure-tracking detection modules.
