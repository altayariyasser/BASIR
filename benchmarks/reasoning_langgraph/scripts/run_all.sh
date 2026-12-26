#!/usr/bin/env bash
# Runs every experiment that has no saved result yet. Safe to stop and start again: finished phases are skipped.
# Usage, from benchmarks/reasoning_langgraph:  bash scripts/run_all.sh [SPEECH_ENV_DIR]
export PYTHONUTF8=1; PY=../../.venv-main/Scripts/python.exe
MODELS="qwen4-35b-a3b gemma4-12b qwen3.5-9b qwen3-8b llama3.1-8b mistral-7b llama3.2-3b allam-7b"
for m in $MODELS; do $PY scripts/run_model.py $m --phases graph,native,memory,context,perf; done
for m in qwen4-35b-a3b gemma4-12b qwen3.5-9b qwen3-8b; do $PY scripts/run_model.py $m --phases thinking; done
if [ -n "$1" ]; then for m in qwen4-35b-a3b gemma4-12b qwen3.5-9b; do $PY scripts/run_combined.py "$1" $m GPU; done; $PY scripts/run_combined.py "$1" gemma4-12b CPU; $PY scripts/run_combined.py "$1" gemma4-12b GPU --on-demand; fi
$PY scripts/make_report.py
