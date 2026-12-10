import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BINARY = os.environ.get("GATEWAY_BINARY", str(ROOT / "build/gateway/can-mqtt-gateway"))


def test_help_and_invalid_argument():
    result = subprocess.run([BINARY, "--help"], capture_output=True, text=True, timeout=3)
    assert result.returncode == 0 and "DRAIN_TIMEOUT_MS" in result.stdout
    result = subprocess.run([BINARY, "--unknown"], capture_output=True, text=True, timeout=3)
    assert result.returncode == 2 and "Unknown argument" in result.stderr


def test_invalid_environment_fails_before_can_open():
    env = dict(os.environ, MAX_INFLIGHT="33", CAN_INTERFACE="does-not-exist")
    result = subprocess.run([BINARY], env=env, capture_output=True, text=True, timeout=3)
    assert result.returncode == 2 and "Invalid MAX_INFLIGHT" in result.stderr


def test_missing_interface_is_actionable():
    env = dict(os.environ, CAN_INTERFACE="cmq-no-such")
    result = subprocess.run([BINARY], env=env, capture_output=True, text=True, timeout=3)
    assert result.returncode == 1 and "SocketCAN open" in result.stderr
