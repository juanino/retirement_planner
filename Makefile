# Simple Makefile for retirement_planner

.DEFAULT_GOAL := help

.PHONY: help clean clean-dry run install

# Use local venv python if available
PY ?= $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python)

help:
	@printf "Available targets:\n"
	@printf "  make help        Show this help message\n"
	@printf "  make install     Install dependencies\n"
	@printf "  make run         Run the planner with config.yaml\n"
	@printf "  make clean-dry   Preview deletion of PDF reports in reports/\n"
	@printf "  make clean       Delete PDF reports in reports/\n"

install:
	$(PY) -m pip install -r requirements.txt

run:
	$(PY) retirement_planner.py --config config.yaml

clean:
	chmod +x clean_reports.sh
	@if [ ! -e "$(CURDIR)/reports" ]; then \
		echo "No reports directory found; nothing to clean."; \
	else \
		NO_CONFIRM=1 ./clean_reports.sh --path "$(CURDIR)/reports"; \
	fi

clean-dry:
	chmod +x clean_reports.sh
	@if [ ! -e "$(CURDIR)/reports" ]; then \
		echo "No reports directory found; nothing to clean."; \
	else \
		./clean_reports.sh --dry-run --path "$(CURDIR)/reports"; \
	fi
