# One-command entry points. `make all` sets everything up and reproduces the study.
PY ?= python3
VENV := .venv
BIN := $(VENV)/bin

.PHONY: all setup data backtest report signals app notebook web test lint clean

all: setup data backtest          ## setup + download prices + full backtest + report

$(BIN)/cpte:
	$(PY) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip
	$(BIN)/pip install -e ".[dev,app]"

setup: $(BIN)/cpte                ## create .venv and install the package

data: setup                       ## download / refresh prices: Yahoo (stocks, ETFs, futures, FX) and FRED (Treasury yields)
	$(BIN)/cpte download

backtest: setup                   ## full study, 5 markets x 7 methods + placebo (about 30 minutes) -> reports/RESULTS.md
	$(BIN)/cpte backtest

report: setup                     ## rebuild the report from saved backtests
	$(BIN)/cpte report

signals: setup                    ## pairs picked from the latest 12 months, with today's z-scores
	$(BIN)/cpte signals

app: setup                        ## Streamlit app at http://localhost:8501
	$(BIN)/cpte app

notebook: setup                   ## re-run the research notebook in place
	$(BIN)/jupyter nbconvert --to notebook --execute --inplace notebooks/research_walkthrough.ipynb

web: setup                        ## static results page -> web/build/index.html at http://localhost:8000
	$(BIN)/python scripts/build_results_page.py web/build/index.html
	cd web/build && ../../$(BIN)/python -m http.server 8000

test: setup                       ## offline unit tests, including look-ahead tests
	$(BIN)/pytest

lint: setup
	$(BIN)/ruff check src tests scripts views streamlit_app.py

clean:
	rm -rf $(VENV) build *.egg-info
