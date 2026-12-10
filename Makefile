.PHONY: check build up test benchmark resilience down demo compose-test native-test
check:
	sudo scripts/preflight.sh
build:
	cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
	cmake --build build --parallel 2
native-test: build
	ctest --test-dir build --output-on-failure
	sudo scripts/with-vcan.sh .venv/bin/pytest -q tests -m 'not performance'
up:
	docker compose up -d --build --wait
compose-test:
	scripts/test-compose.sh
test: native-test compose-test container-test monitor-test
benchmark: build
	sudo scripts/with-vcan.sh .venv/bin/pytest -q tests -m performance
resilience: build
	sudo scripts/with-vcan.sh .venv/bin/pytest -q tests -m resilience
demo:
	docker compose --profile demo run --rm simulator
down:
	docker compose --profile demo down -v --remove-orphans
.PHONY: monitor-up monitor-down monitor-test
monitor-up:
	docker compose -f compose.yaml -f compose.monitoring.yaml --profile monitoring up -d --build --wait
monitor-down:
	docker compose -f compose.yaml -f compose.monitoring.yaml --profile monitoring down -v --remove-orphans
monitor-test:
	scripts/test-monitoring.sh

# Include monitoring definitions so existing Grafana/Prometheus are recognized.
SIMULATOR_COMPOSE = docker compose -f compose.yaml -f compose.monitoring.yaml -f compose.simulator.yaml --profile demo
.PHONY: simulator-run simulator-stop simulator-kill
simulator-run:
	$(SIMULATOR_COMPOSE) up -d --build simulator
simulator-stop:
	$(SIMULATOR_COMPOSE) stop simulator
simulator-kill:
	$(SIMULATOR_COMPOSE) kill simulator

.PHONY: container-test resource-profiles
container-test:
	RESOURCE_PROFILES=0 scripts/test-container-suite.sh
resource-profiles:
	scripts/test-container-suite.sh
