@echo off
cd /d "%~dp0"
python srim_batch_runner.py --runs-csv srim_runs.csv --target-csv target_layers.csv --srim-dir "C:\Program Files (x86)\SRIM" --output-dir outputs
pause
