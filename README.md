# CAN → MQTT Router

A Linux C gateway forwarding classical SocketCAN frames to MQTT, based on
[the version 2 specification](docs/CAN_MQTT_Exigences_et_Conception_v2.pdf).

**Status:** native gateway implemented with local Release, ASan/UBSan and TSan
integration tests. Docker deployment and final acceptance are still in progress.

See [development plan](docs/DEVELOPMENT_PLAN.md),
[validation matrix](docs/VALIDATION.md), and [development log](docs/DEVELOPMENT_LOG.md).
