#!/bin/bash

echo "==================================="
echo " RUNNING FERRARI QUALITY CHECKS"
echo "==================================="

mkdir -p reports

echo "1. Running flake8 (PEP8 compliance)..."
flake8 . --max-line-length=100 --exclude=.git,__pycache__,venv > reports/flake8_output.txt
FLAKE_ERRORS=$(wc -l < reports/flake8_output.txt)

echo "2. Running pylint (Code quality score)..."
pylint analysis database ingestion dashboard api --fail-under=7.0 > reports/pylint_output.txt
PYLINT_SCORE=$(grep "Your code has been rated at" reports/pylint_output.txt | awk '{print $7}')

echo "3. Running pytest (Reliability tests with coverage)..."
pytest tests/ -v --cov=. --cov-report=term-missing --cov-report=html:reports/coverage_html > reports/pytest_output.txt

# Final report
{
    echo "==================================="
    echo " FERRARI TOOL CODE QUALITY REPORT"
    echo " Generated: $(date)"
    echo "==================================="
    echo "flake8 errors: $FLAKE_ERRORS"
    echo "pylint score: $PYLINT_SCORE"
    echo "==================================="
} > reports/quality_report.txt

echo -e "\n==================================="
echo " CODE QUALITY SUMMARY"
echo "==================================="
echo "flake8: $FLAKE_ERRORS warnings/errors"
echo "pylint score: $PYLINT_SCORE"
echo "==================================="
echo "Full report saved: reports/quality_report.txt"
echo "==================================="
