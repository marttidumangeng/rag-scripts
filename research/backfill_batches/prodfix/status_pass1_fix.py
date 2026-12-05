import json, os
from django.db import transaction
from common.models import Company
ROWS = [{'id': 32, 'name': 'Ecovacs Robotics \u79d1\u6c83\u65af\u673a\u5668\u4eba', 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'SSE', 'stock_ticker': '603486'}}, {'id': 292, 'name': 'Kongsberg Maritime', 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'OSE', 'stock_ticker': 'KMAR'}}, {'id': 329, 'name': 'MicroPort MedBot (\u5fae\u521b\u673a\u5668\u4eba)', 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'HKEX', 'stock_ticker': '2252'}}, {'id': 2331, 'name': 'Micro-Star International (MSI)', 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'TWSE', 'stock_ticker': '2377'}}, {'id': 2639, 'name': 'Neofect', 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'KOSDAQ', 'stock_ticker': '290660'}}, {'id': 1060, 'name': "Shanghai MOONS' Electric Co., Ltd.\uff08\u4e0a\u6d77\u9e23\u5fd7\u7535\u5668\u80a1\u4efd\u6709\u9650\u516c\u53f8\uff09", 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'SSE', 'stock_ticker': '603728'}}, {'id': 2337, 'name': 'Shin Kong Security', 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'TWSE', 'stock_ticker': '9925'}}, {'id': 321, 'name': 'Vicarious Surgical', 'expect': {'stock_exchange': '', 'stock_ticker': ''}, 'set': {'stock_exchange': 'NYSE', 'stock_ticker': 'RBOT'}}, {'id': 1912, 'name': 'Hirata', 'expect': {'company_status': ''}, 'set': {'company_status': 'public'}}, {'id': 1990, 'name': 'Henggong Precision Equipment Co., Ltd.', 'expect': {'company_status': 'private', 'stock_exchange': '', 'stock_ticker': ''}, 'set': {'company_status': 'public', 'stock_exchange': 'SZSE', 'stock_ticker': '301261'}}, {'id': 804, 'name': '6 River Systems (Shopify) - Ocado Group', 'expect': {'company_status': 'private', 'company_maturity': 'public_company'}, 'set': {'company_status': 'subsidiary', 'company_maturity': ''}}, {'id': 190, 'name': 'ABB Robotics', 'expect': {'company_status': 'public', 'company_maturity': 'public_company'}, 'set': {'company_status': 'subsidiary', 'company_maturity': ''}}, {'id': 7, 'name': 'Aethon', 'expect': {'company_status': 'private', 'company_maturity': 'public_company'}, 'set': {'company_status': 'subsidiary', 'company_maturity': ''}}, {'id': 242, 'name': 'Balyo', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 256, 'name': 'Berkshire Grey', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 18, 'name': 'Boston Dynamics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 774, 'name': 'DENSO Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 428, 'name': 'Exail Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 227, 'name': 'Hanwha Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 2060, 'name': 'Hexagon Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 204, 'name': 'Hik Robot \u6d77\u5eb7\u673a\u5668\u4eba', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 49, 'name': 'Hyundai Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 773, 'name': 'Kawasaki Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 1396, 'name': 'KUKA', 'expect': {'company_status': 'public', 'company_maturity': 'public_company'}, 'set': {'company_status': 'subsidiary', 'company_maturity': ''}}, {'id': 288, 'name': 'Rheinmetall Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 141, 'name': 'senseFly (AgEagle)', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'subsidiary'}}, {'id': 42, 'name': 'German Aerospace Center (DLR)', 'expect': {'company_status': 'public', 'company_maturity': 'public_company'}, 'set': {'company_status': 'institution', 'company_maturity': ''}}, {'id': 816, 'name': 'Home Team Science and Technology Agency (with A*STAR Institute for Infocomm Research)', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'institution'}}, {'id': 50, 'name': 'IIT (Italian Institute of Technology)', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'institution'}}, {'id': 53, 'name': 'KAIST', 'expect': {'company_status': 'public', 'company_maturity': 'public_company'}, 'set': {'company_status': 'institution', 'company_maturity': ''}}, {'id': 128, 'name': 'NASA Johnson Space Center', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'institution'}}, {'id': 1284, 'name': 'Ningbo Institute of Materials Technology & Engineering, Chinese Academyof Sciences (NIMTE)', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'institution'}}, {'id': 250, 'name': 'Blue Ocean Robotics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'private'}}, {'id': 328, 'name': 'Asensus Surgical', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'private'}}, {'id': 147, 'name': 'Ekso Bionics', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'private'}}, {'id': 362, 'name': 'Nilfisk', 'expect': {'company_status': 'public'}, 'set': {'company_status': 'private'}}, {'id': 17, 'name': 'Bosch', 'expect': {'company_maturity': 'public_company'}, 'set': {'company_maturity': ''}}]
def run():
    apply = os.environ.get("STATUS_FIX_APPLY") == "1"
    ids = [r["id"] for r in ROWS]
    found = {c.id: c for c in Company.objects.filter(id__in=ids)}
    assert len(found) == len(ROWS) == 37, ("count", len(found), len(ROWS))
    problems = []
    for r in ROWS:
        c = found[r["id"]]
        if c.name != r["name"]:
            problems.append((r["id"], "name", c.name))
        for f, v in r["expect"].items():
            if (getattr(c, f) or "") != v:
                problems.append((r["id"], f, getattr(c, f), "expected", v))
    assert not problems, problems
    snapshot = [dict(id=c.id, name=c.name, company_status=c.company_status, stock_exchange=c.stock_exchange, stock_ticker=c.stock_ticker, company_maturity=c.company_maturity) for c in found.values()]
    print("SNAPSHOT " + json.dumps(snapshot, ensure_ascii=True))
    for r in ROWS:
        print("PLAN", r["id"], ascii(r["name"]), json.dumps(r["expect"]), "->", json.dumps(r["set"]))
    if not apply:
        print("DRY RUN - nothing written", len(ROWS), "companies")
        return
    with transaction.atomic():
        for r in ROWS:
            c = found[r["id"]]
            for f, v in r["set"].items():
                setattr(c, f, v)
            c.save(update_fields=list(r["set"]))
    after = {c.id: c for c in Company.objects.filter(id__in=ids)}
    bad = [r["id"] for r in ROWS if any((getattr(after[r["id"]], f) or "") != v for f, v in r["set"].items())]
    assert not bad, ("not written", bad)
    print("APPLIED", len(ROWS), "companies")

run()
