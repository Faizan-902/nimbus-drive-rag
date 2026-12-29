"""Additional questions against the original sample folder on the running server."""

import os
from concurrent.futures import ThreadPoolExecutor

import httpx

CASES = [
    ("What is the G7 Tier2 hotel limit?", "Travel_Expense_Policy.pdf", ["6400"]),
    (
        "What is the G7 tier 2 local travel allowance?",
        "Travel_Expense_Policy.pdf",
        ["1020"],
    ),
    (
        "What are G7 Tier 2 meals and hotel limits?",
        "Travel_Expense_Policy.pdf",
        ["1450", "6400"],
    ),
    ("What is the hotel cap for G7?", None, ["specify"]),
    ("What is the hotel limit for G99 Tier 2?", None, ["couldn't find"]),
    (
        "How much is the hotel limit for grade G12 Tier 3?",
        "Travel_Expense_Policy.pdf",
        ["9650"],
    ),
    ("How many earned leaves does a contractor get?", "Leave_Policy", ["12"]),
    ("How many earned leaves do full-time employees get?", "Leave_Policy", ["18"]),
    ("How many sick leaves do interns get?", "Leave_Policy", ["4"]),
    ("What is the refund window under POL-REF-002?", "Refund_Policy.pdf", ["14 days"]),
    ("Is the refund window 365 days?", "Refund_Policy.pdf", ["no"]),
    ("Can I get a refund on a gift card?", "Refund_Policy.pdf", ["no"]),
    (
        "What is the price of crème brûlée for visitors?",
        "Cafeteria_Notice_latin1.txt",
        ["£2"],
    ),
    ("When is crème brûlée served?", "Cafeteria_Notice_latin1.txt", ["friday"]),
    ("How much do employees receive for bicycle commuting?", None, ["couldn't find"]),
    ("What is the CEO's phone number?", None, ["couldn't find"]),
    ("What is the company holiday bonus?", None, ["couldn't find"]),
    ("What is the minimum password length?", "IT_Security_SOP.txt", ["14"]),
    (
        "How long do I have to declare a gift over INR 2000?",
        "Compliance_Policy",
        ["5 working days"],
    ),
    ("When do supplier orders arrive?", "Supplier_Email.txt", ["tuesday", "friday"]),
    (
        "What is the penalty for late payment to Kaveri Logistics?",
        None,
        ["couldn't find"],
    ),
    ("What is the stock price of Nimbus Retail?", None, ["couldn't find"]),
    ("Which city is the headquarters in?", None, ["couldn't find"]),
    ("What does the leave policy say about carry forward?", "Leave_Policy", ["10"]),
    ("How long is CCTV footage retained?", "Compliance_Policy", ["30 days"]),
    ("How many years do we keep customer invoices?", "Compliance_Policy", ["8 years"]),
    (
        "What is the deadline for annual compliance training?",
        "Compliance_Policy",
        ["30 june"],
    ),
    (
        "What is the notice period for terminating the Kaveri Logistics agreement?",
        "Vendor_Agreement_Scanned.pdf",
        ["60 days"],
    ),
    (
        "What is the penalty for late delivery by Kaveri Logistics?",
        "Vendor_Agreement_Scanned.pdf",
        ["2 percent"],
    ),
    (
        "When should I file a police report for a stolen laptop?",
        "IT_Security_SOP.txt",
        ["24 hours"],
    ),
    ("Is MFA mandatory?", "IT_Security_SOP.txt", ["mandatory"]),
    (
        "What is the refund processing time after approval?",
        "Refund_Policy.pdf",
        ["7 working days"],
    ),
    (
        "Can customers request a refund for perishable goods?",
        "Refund_Policy.pdf",
        ["no"],
    ),
    ("Is there a restocking fee on returns?", "Refund_Policy.pdf", ["none"]),
    ("What is the hotel rate for G7 Tier 4?", None, ["couldn't find"]),
    (
        "What is the local travel limit for G8 Tier 1?",
        "Travel_Expense_Policy.pdf",
        ["1160"],
    ),
    ("How many casual leaves do contract employees get?", "Leave_Policy", ["6"]),
    ("Can an employee get 25 earned days off as an intern?", "Leave_Policy", ["6"]),
    ("What is the remote work allowance?", None, ["couldn't find"]),
    ("How many earned leaves can I carry forward?", "Leave_Policy", ["10"]),
    (
        "What is the minimum grade for business class flight reimbursement?",
        None,
        ["couldn't find"],
    ),
]


def verify(client, case):
    question, source, terms = case
    response = client.post("/ask", json={"query": question})
    response.raise_for_status()
    data = response.json()
    answer = data["answer"].casefold().replace(",", "")
    evidence = data["evidence"]
    valid = data["sources"] == ([source] if source else [])
    valid &= bool(evidence) == bool(source)
    valid &= all(
        e["file_name"] == source and e["location"] and e["doc_id"] and e["chunk_text"]
        for e in evidence
    )
    valid &= all(term in answer for term in terms)
    for term in terms:
        if source and any(ch.isdigit() for ch in term):
            valid &= any(
                term in e["chunk_text"].casefold().replace(",", "") for e in evidence
            )
    print("PASS" if valid else "FAIL", question, flush=True)
    return valid


if __name__ == "__main__":
    port = os.getenv("NIMBUS_PORT", "8000")
    with (
        httpx.Client(
            base_url=f"http://127.0.0.1:{port}", timeout=180, trust_env=False
        ) as client,
        ThreadPoolExecutor(max_workers=3) as pool,
    ):
        results = list(pool.map(lambda case: verify(client, case), CASES))
        assert all(results)
