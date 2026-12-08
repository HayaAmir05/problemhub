"""Quality gate for the ZAP baseline report.

Fails on any Medium/High alert unless that exact (plugin id, alert name) pair is listed with a
justification in infra/zap/accepted-risks.tsv.

Usage: python scripts/zap_gate.py reports/zap/zap-report.json infra/zap/accepted-risks.tsv
"""

import json
import sys


def load_accepted(path: str) -> set[tuple[str, str]]:
    accepted = set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            plugin, name, reason = (line.rstrip("\n").split("\t") + ["", ""])[:3]
            if not reason.strip():
                raise SystemExit(f"accepted risk without justification: {plugin} {name}")
            accepted.add((plugin, name))
    return accepted


def main(report_path: str, accepted_path: str) -> int:
    accepted = load_accepted(accepted_path)
    with open(report_path, encoding="utf-8") as f:
        report = json.load(f)

    blocking = []
    for site in report.get("site", []):
        for alert in site.get("alerts", []):
            plugin, name = alert["pluginid"], alert["name"]
            serious = int(alert["riskcode"]) >= 2
            status = "accepted" if (plugin, name) in accepted else ("BLOCKING" if serious else "")
            print(f"  [{alert['riskdesc']}] {plugin} {name} ({alert['count']}x) {status}")
            if serious and (plugin, name) not in accepted:
                blocking.append(name)

    print(f"zap gate: {len(blocking)} blocking Medium/High alert(s) -> {'FAIL' if blocking else 'PASS'}")
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
