"""Download complaint narratives from the CFPB Consumer Complaint Database
public API and convert them into this project's format.

    python scripts/download_cfpb.py --size 500 --out data/complaints.cfpb.jsonl

API documentation: https://cfpb.github.io/api/ccdb/api.html
Narratives are published only with the consumer's consent and are scrubbed of
personal data by the CFPB, but treat them as sensitive anyway.
"""

from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request

API = "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/"

PRODUCT_MAP = {
    "Credit card": "credit_card",
    "Credit card or prepaid card": "credit_card",
    "Mortgage": "mortgage",
    "Checking or savings account": "bank_account",
    "Bank account or service": "bank_account",
    "Vehicle loan or lease": "personal_loan",
    "Payday loan, title loan, or personal loan": "personal_loan",
    "Payday loan, title loan, personal loan, or advance loan": "personal_loan",
    "Consumer Loan": "personal_loan",
    "Debt collection": "debt_collection",
    "Credit reporting, credit repair services, or other personal consumer reports": "credit_report",
    "Credit reporting or other personal consumer reports": "credit_report",
    "Credit reporting": "credit_report",
}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--size", type=int, default=500)
    p.add_argument("--out", default="data/complaints.cfpb.jsonl")
    a = p.parse_args()

    params = {"size": a.size, "has_narrative": "true", "format": "json", "no_aggs": "true", "sort": "created_date_desc"}
    url = API + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.load(r)
    hits = data if isinstance(data, list) else data.get("hits", {}).get("hits", [])

    n = 0
    with open(a.out, "w", encoding="utf-8") as f:
        for h in hits:
            s = h.get("_source", h)
            product = PRODUCT_MAP.get(s.get("product", ""))
            narrative = s.get("complaint_what_happened") or ""
            if not product or len(narrative) < 40:
                continue
            row = {
                "id": f"CFPB{s.get('complaint_id')}",
                "product": product,
                "issue": s.get("issue", ""),
                "narrative": narrative,
                "resolution": s.get("company_response", ""),
                "date": (s.get("date_received") or "")[:10],
            }
            f.write(json.dumps(row) + "\n")
            n += 1
    print(f"Wrote {n} complaints to {a.out}")


if __name__ == "__main__":
    main()
