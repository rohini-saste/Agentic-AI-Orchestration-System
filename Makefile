.PHONY: run test eval clean docker-build docker-up

run:
	python run.py

test:
	pytest -v

eval:
	python scripts/evaluate_agents.py

demo:
	python scripts/demo_scenario.py

clean:
	rm -rf __pycache__ .pytest_cache factorymind.db digital_twin/factory.usda

docker-build:
	docker build -t factorymind:latest .

docker-up:
	docker compose up --build
