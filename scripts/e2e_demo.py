"""端到端演示链路验收脚本。"""

from __future__ import annotations

import json
import sys
import time
import uuid

import httpx

BASE = "http://127.0.0.1:8000"


def sid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=60.0)
    print("1) health")
    h = client.get("/health")
    print(h.status_code, h.json())
    if h.status_code != 200 or h.json().get("database") != "up":
        print("FAIL health")
        return 1

    headers_admin = {"X-Role": "admin", "Content-Type": "application/json"}
    headers_rev = {"X-Role": "reviewer", "Content-Type": "application/json", "X-Operator": "rev1"}

    print("2) rules count")
    rules = client.get("/api/risk/rules", headers=headers_admin).json()
    print("rules=", len(rules))
    if len(rules) < 24:
        print("FAIL rules < 24 (run: python seed_data.py)")
        return 1
    codes = {r["rule_code"] for r in rules}
    for need in ("BLACKLIST_USER", "BLACKLIST_ADDRESS", "BLACKLIST_IP", "GRAY_OR_DEMO", "GRAY_IN_DEMO"):
        if need not in codes:
            print("FAIL missing", need)
            return 1

    print("3) redline blacklist user")
    src1 = sid("src")
    body1 = {
        "event_type": "order_create",
        "source_id": src1,
        "user_id": "bad_user_001",
        "order_id": sid("ord"),
        "payload": {
            "amount": 199,
            "item_count": 1,
            "discount": 0,
            "payment_method": "alipay",
            "ip": "198.51.100.10",
            "address_text": "北京市朝阳区正常路 1 号",
        },
    }
    r1 = client.post("/api/risk/check", headers=headers_admin, content=json.dumps(body1))
    d1 = r1.json()
    print(r1.status_code, d1.get("decision"), d1.get("decision_source"), d1.get("case_id"))
    if d1.get("decision") != "reject" or d1.get("decision_source") != "redline" or not d1.get("case_id"):
        print("FAIL redline", d1)
        return 1

    print("3b) idempotent")
    r1b = client.post("/api/risk/check", headers=headers_admin, content=json.dumps(body1)).json()
    if not r1b.get("idempotent") or r1b.get("assessment_id") != d1.get("assessment_id"):
        print("FAIL idempotent", r1b)
        return 1

    print("4) clean pass")
    body2 = {
        "event_type": "order_pay",
        "source_id": sid("src"),
        "user_id": "good_user_001",
        "order_id": sid("ord"),
        "payload": {
            "amount": 88,
            "item_count": 1,
            "discount": 0,
            "payment_method": "alipay",
            "ip": "198.51.100.20",
            "address_text": "杭州市西湖区平安路 2 号",
        },
    }
    d2 = client.post("/api/risk/check", headers=headers_admin, content=json.dumps(body2)).json()
    print(d2.get("decision"), d2.get("decision_source"), d2.get("case_id"), d2.get("rule_hits"))
    if d2.get("decision") != "pass" or d2.get("case_id"):
        print("FAIL clean pass", d2)
        return 1

    print("5) gray path (cod -> GRAY_IN_DEMO, expect llm or degraded manual_review)")
    body3 = {
        "event_type": "order_create",
        "source_id": sid("src"),
        "user_id": "gray_user_001",
        "order_id": sid("ord"),
        "payload": {
            "amount": 500,
            "item_count": 2,
            "discount": 0,
            "payment_method": "cod",
            "ip": "198.51.100.30",
            "address_text": "广州市天河区测试路 3 号",
        },
    }
    d3 = client.post("/api/risk/check", headers=headers_admin, content=json.dumps(body3)).json()
    print(
        d3.get("decision"),
        d3.get("decision_source"),
        d3.get("case_id"),
        d3.get("llm_hint"),
    )
    if d3.get("decision_source") not in ("llm", "llm_degraded"):
        print("FAIL gray source", d3)
        return 1
    if d3.get("decision") == "pass" and not d3.get("case_id"):
        print("gray suggested pass without case — ok")
    elif d3.get("decision") == "manual_review" and d3.get("case_id"):
        print("gray -> manual_review case — ok")
        case_id = d3["case_id"]
    else:
        # reject_suggest also becomes manual_review
        if not d3.get("case_id") and d3.get("decision") != "pass":
            print("FAIL gray case", d3)
            return 1
        case_id = d3.get("case_id")

    # use redline case for review demo
    case_id = d1["case_id"]
    print("6) admin cannot review")
    bad = client.post(
        "/api/risk/cases/review",
        headers=headers_admin,
        content=json.dumps(
            {"case_id": case_id, "review_result": "approved", "review_remark": "admin try"}
        ),
    )
    if bad.status_code != 403:
        print("FAIL admin review should 403", bad.status_code, bad.text)
        return 1

    print("7) reviewer approve")
    ok = client.post(
        "/api/risk/cases/review",
        headers=headers_rev,
        content=json.dumps(
            {"case_id": case_id, "review_result": "approved", "review_remark": "demo ok"}
        ),
    )
    print(ok.status_code)
    if ok.status_code != 200:
        print("FAIL review", ok.text)
        return 1
    detail = ok.json()
    if detail.get("case_status") != "approved":
        print("FAIL status", detail)
        return 1

    print("8) profile + dashboard")
    prof = client.get("/api/risk/users/bad_user_001/profile", headers=headers_admin).json()
    dash = client.get("/api/risk/dashboard", headers=headers_admin).json()
    print("profile events", prof.get("event_count"), "dash events", dash.get("event_count"))
    if dash.get("event_count", 0) < 1:
        print("FAIL dashboard")
        return 1

    print("9) IP blacklist")
    body4 = {
        "event_type": "order_create",
        "source_id": sid("src"),
        "user_id": "ip_victim",
        "order_id": sid("ord"),
        "payload": {
            "amount": 120,
            "item_count": 1,
            "discount": 0,
            "payment_method": "wechat",
            "ip": "203.0.113.66",
            "address_text": "深圳市南山区正常地址",
        },
    }
    d4 = client.post("/api/risk/check", headers=headers_admin, content=json.dumps(body4)).json()
    print(d4.get("decision"), d4.get("decision_source"), [x.get("rule_code") for x in d4.get("rule_hits", [])])
    if d4.get("decision") != "reject" or "BLACKLIST_IP" not in [
        x.get("rule_code") for x in d4.get("rule_hits", [])
    ]:
        print("FAIL ip blacklist", d4)
        return 1

    print("ALL PASS")
    return 0


if __name__ == "__main__":
    # small wait helper if server just started
    for _ in range(20):
        try:
            httpx.get(f"{BASE}/health", timeout=2.0)
            break
        except Exception:
            time.sleep(0.5)
    raise SystemExit(main())
