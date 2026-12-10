#!/usr/bin/env python3
"""Exercise Grafana in a browser with real traffic, broker outage and recovery."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import time
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright


def get_json(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)


def wait_for(predicate, description, timeout=60):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                return value
        except (OSError, ValueError) as exc:
            last = str(exc)
        time.sleep(.5)
    raise AssertionError(f"Timeout: {description}; last error: {last}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', required=True)
    parser.add_argument('--grafana', required=True)
    parser.add_argument('--prometheus', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    dc = ['docker', 'compose', '-p', args.project, '-f', 'compose.yaml',
          '-f', 'compose.monitoring.yaml', '--profile', 'monitoring']

    def query(expression):
        value = get_json(args.prometheus + '/api/v1/query?' + urllib.parse.urlencode({'query': expression}))
        assert value['status'] == 'success', value
        return [float(r['value'][1]) for r in value['data']['result']]

    def scalar(expression):
        data = query(expression)
        return data[0] if data else None

    target = wait_for(lambda: [t for t in get_json(args.prometheus + '/api/v1/targets')['data']['activeTargets']
                               if t['labels']['job'] == 'can-gateway' and t['health'] == 'up'], 'Prometheus target UP')
    wait_for(lambda: scalar('can_mqtt_received_total') > 100, 'live CAN traffic')
    wait_for(lambda: len(query('rate(can_mqtt_publication_latency_seconds_count[1m])')) == 3
             and all(v > 0 for v in query('rate(can_mqtt_publication_latency_seconds_count[1m])')),
             'positive throughput in all three QoS classes')
    dashboards = {}
    for uid in ['can-overview', 'can-resilience']:
        dashboards[uid] = get_json(args.grafana + '/api/dashboards/uid/' + uid)
        assert dashboards[uid]['meta']['provisioned']
    loss = next(p for p in dashboards["can-overview"]["dashboard"]["panels"] if p["title"] == "Gateway loss")
    assert loss["fieldConfig"]["defaults"]["color"]["mode"] == "thresholds"
    errors = []
    screenshots = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width':1600,'height':1200}, device_scale_factor=1)
        page.on('pageerror', lambda error: errors.append(str(error)))
        def capture(uid, slug, filename, expected):
            page.goto(f'{args.grafana}/d/{uid}/{slug}?from=now-5m&to=now&refresh=5s&kiosk&theme=dark', wait_until='networkidle', timeout=60000)
            page.get_by_text(expected, exact=True).first.wait_for(state='visible', timeout=30000)
            wait_for(lambda: page.locator('canvas').count() >= 4, 'rendered graph canvases', 20)
            # Let the browser paint graphs before capturing actual pixels.
            page.wait_for_timeout(2000)
            text = page.locator('body').inner_text()
            assert 'No data' not in text and 'Panel plugin not found' not in text, text
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2'), 'horizontal overflow'
            path = args.output / filename
            page.screenshot(path=str(path), full_page=True)
            screenshots.append(str(path))
            print('Screenshot:', path, flush=True)
        capture('can-overview','overview','grafana-overview-healthy.png','ONLINE')
        subprocess.run(dc + ['stop','broker'], check=True, timeout=20)
        try:
            wait_for(lambda: scalar('can_mqtt_online') == 0 and scalar('can_mqtt_dropped_total') > 0,
                     'offline queue saturation and counted drops', 30)
            capture('can-overview','overview','grafana-overview-offline.png','OFFLINE')
            capture('can-resilience','resilience','grafana-resilience-outage.png','CONSISTENT')
        finally:
            subprocess.run(dc + ['start','broker'], check=True, timeout=20)
        wait_for(lambda: scalar('can_mqtt_online') == 1 and scalar('can_mqtt_reconnections_total') >= 1,
                 'broker reconnection', 60)
        capture('can-overview','overview','grafana-overview-recovered.png','ONLINE')
        assert scalar('can_mqtt_accounting_ok') == 1
        # Check every scraped sample through the outage, not only the final value.
        maximum_inflight = scalar('max_over_time(can_mqtt_inflight[5m])')
        inflight_limit = scalar('can_mqtt_inflight_limit')
        assert maximum_inflight is not None and inflight_limit is not None
        assert 0 <= maximum_inflight <= inflight_limit <= 32
        assert scalar('can_mqtt_queue_high_water') == 1024
        assert scalar('can_mqtt_dropped_total') > 0
        assert all(math.isfinite(x) for x in query('histogram_quantile(0.95, sum by (le,qos) (rate(can_mqtt_publication_latency_seconds_bucket[1m])))'))
        assert not errors, errors
        browser.close()
    report = dict(result='PASS', target=target, screenshots=screenshots,
                  received=scalar('can_mqtt_received_total'), completed=scalar('can_mqtt_completed_total'),
                  dropped=scalar('can_mqtt_dropped_total'), reconnections=scalar('can_mqtt_reconnections_total'),
                  accounting_ok=scalar('can_mqtt_accounting_ok'), browser_errors=errors,
                  maximum_inflight_observed=maximum_inflight, inflight_limit=inflight_limit,
                  dashboards={k:v['dashboard']['title'] for k,v in dashboards.items()})
    (args.output/'monitoring-report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
