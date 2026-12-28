"""Expected answers for the initial Nimbus Drive folder."""

CASES = [
    (
        "What is our refund policy?",
        "Refund_Policy.pdf",
        ["14 days", "unused", "7 working days"],
    ),
    (
        "What are our company policies on compliance?",
        "Compliance_Policy",
        ["2000", "8 years", "30 days", "june"],
    ),
    ("How many earned leaves does an intern get?", "Leave_Policy", ["6"]),
    (
        "What is the hotel limit for grade G7 in a Tier 2 city?",
        "Travel_Expense_Policy.pdf",
        ["6400"],
    ),
    (
        "What should I do if I lose my laptop?",
        "IT_Security_SOP.txt",
        ["helpdesk", "2 hours"],
    ),
    ("What does SOP-SEC-014 cover?", "IT_Security_SOP.txt", ["laptop"]),
    ("What is the annual learning budget?", "Employee_Handbook.pdf", ["25000"]),
    (
        "What are the payment terms with Kaveri Logistics?",
        "Vendor_Agreement_Scanned.pdf",
        ["45 days", "invoice"],
    ),
    ("When are supplier deliveries?", "Supplier_Email.txt", ["tuesday", "friday"]),
    ("What is the CEO's salary?", None, []),
    ("What is our stock option policy?", None, []),
]


def check_answers(client, by_id, cases):
    failures = []
    for q, source, terms in cases:
        response = client.post("/ask", json={"query": q})
        response.raise_for_status()
        result = response.json()
        evidence = result["evidence"]
        valid = result["sources"] == ([source] if source else []) and bool(
            evidence
        ) == bool(source)
        valid &= all(
            e["source"] == "gdrive"
            and e["doc_id"]
            and e["file_name"] == source
            and e["chunk_text"]
            and (by_id is None or by_id.get(e["doc_id"]) == source)
            for e in evidence
        )
        normalized = result["answer"].lower().replace(",", "")
        valid &= all(term in normalized for term in terms)
        if not source:
            valid &= "couldn't find" in normalized
        print("PASS" if valid else "FAIL", q, flush=True)
        if not valid:
            failures.append(q)
    assert not failures, failures
