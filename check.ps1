# Run every quality gate locally (Windows PowerShell)
python -m ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m mypy src app.py --ignore-missing-imports
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python scripts/eval_pipeline.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "All gates passed."
