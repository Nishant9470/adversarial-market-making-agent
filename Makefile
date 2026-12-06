.PHONY: run test benchmark check
run:
	python3 -m market_maker.cli.main run --input data/sample/sample_events.json --output results.json
test:
	python3 -m pytest
benchmark:
	python3 -m market_maker.cli.main benchmark --seeds 7,11,19 --output benchmark.json
check: test
	python3 -m market_maker.cli.main run --scenario adversarial --seed 29 --output check.json
