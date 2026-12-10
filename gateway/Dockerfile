# Refresh digests and package pins together through a tested PR.
ARG UBUNTU_IMAGE=ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
FROM ${UBUNTU_IMAGE} AS build
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential=12.10ubuntu1 cmake=3.28.3-1build7 pkg-config=1.8.1-2build1 \
    libmosquitto-dev=2.0.18-1build3 && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:b84a963b5a92888ae3b7d183af388b1152f51db1427b0701649e8c315b891bb2 https://codeload.github.com/linux-can/can-utils/tar.gz/01083a64ebf28cc716efe2d2fd51c141042ae34b /tmp/can-utils.tar.gz
RUN mkdir /opt/can-utils && tar -xzf /tmp/can-utils.tar.gz --strip-components=1 -C /opt/can-utils \
    && cmake -S /opt/can-utils -B /opt/can-utils-build -DCMAKE_BUILD_TYPE=Release \
    && cmake --build /opt/can-utils-build --parallel 2 --target cangen canplayer \
    && mkdir -p /out/tools && cp /opt/can-utils-build/cangen /opt/can-utils-build/canplayer /out/tools/
WORKDIR /src
COPY CMakeLists.txt ./
COPY gateway ./gateway
RUN cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
    -DCMAKE_INSTALL_PREFIX=/out && cmake --build build --parallel 2 \
    && cmake --install build

FROM ${UBUNTU_IMAGE} AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmosquitto1=2.0.18-1build3 ca-certificates=20261130ubuntu0.24.04.1 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /out/bin/can-mqtt-gateway /usr/local/bin/
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/can-mqtt-gateway"]

FROM ${UBUNTU_IMAGE} AS can-bus
RUN apt-get update && apt-get install -y --no-install-recommends \
    iproute2=6.1.0-1ubuntu6.4 && rm -rf /var/lib/apt/lists/*
COPY infrastructure/can-bus/start.sh /usr/local/bin/can-bus
ENTRYPOINT ["/usr/local/bin/can-bus"]

FROM ${UBUNTU_IMAGE} AS test-tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3=3.12.3-0ubuntu2.1 python3-venv=3.12.3-0ubuntu2.1 \
    mosquitto=2.0.18-1build3 mosquitto-clients=2.0.18-1build3 \
    ca-certificates=20261130ubuntu0.24.04.1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY tests/requirements.txt /app/tests/requirements.txt
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r tests/requirements.txt
ENV PATH="/opt/venv/bin:$PATH" GATEWAY_BINARY=/usr/local/bin/can-mqtt-gateway
COPY --from=build /out/bin/can-mqtt-gateway /usr/local/bin/
COPY --from=build /out/tools/ /usr/local/bin/
COPY simulator /app/simulator
COPY tests /app/tests
COPY scripts/compose_smoke.py /app/scripts/compose_smoke.py
COPY pytest.ini /app/
ENTRYPOINT ["python", "/app/scripts/compose_smoke.py"]
