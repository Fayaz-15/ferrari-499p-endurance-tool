@echo off
setlocal enabledelayedexpansion

echo ===================================
echo  RUNNING FERRARI QUALITY CHECKS
echo ===================================

:: Ensure reports directory exists
if not exist "reports" mkdir reports

echo 1. Running flake8 (PEP8 compliance)...
flake8 . --max-line-length=100 --exclude=.git,__pycache__,venv > reports/flake8_output.txt
for /f %%a in ('type reports\flake8_output.txt ^| find /c /v ""') do set FLAKE_ERRORS=%%a

echo 2. Running pylint (Code quality score)...
pylint analysis database ingestion dashboard api --fail-under=7.0 > reports/pylint_output.txt
:: Extract score using findstr
for /f "tokens=7" %%i in ('findstr "Your code has been rated at" reports\pylint_output.txt') do (
    set PYLINT_SCORE=%%i
)

echo 3. Running pytest (Reliability tests with coverage)...
pytest tests/ -v --cov=. --cov-report=term-missing --cov-report=html:reports/coverage_html > reports/pytest_output.txt
for /f %%a in ('findstr /C:"passed" reports\pytest_output.txt ^| findstr /C:"failed" /v') do set PYTEST_SUMMARY=%%a

:: Generate final report
echo =================================== > reports/quality_report.txt
echo  FERRARI TOOL CODE QUALITY REPORT   >> reports/quality_report.txt
echo  Generated: %date% %time%           >> reports/quality_report.txt
echo =================================== >> reports/quality_report.txt
echo flake8 errors: %FLAKE_ERRORS%       >> reports/quality_report.txt
echo pylint score: %PYLINT_SCORE%        >> reports/quality_report.txt
echo pytest results: See reports/pytest_output.txt >> reports/quality_report.txt
echo =================================== >> reports/quality_report.txt

echo.
echo ===================================
echo  CODE QUALITY SUMMARY
echo ===================================
echo flake8: %FLAKE_ERRORS% warnings/errors
echo pylint score: %PYLINT_SCORE%
echo ===================================
echo Full report saved: reports/quality_report.txt
echo ===================================
