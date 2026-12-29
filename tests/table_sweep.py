"""Check retrieval and cell selection against every indexed sample table row."""

from search.answer import lookup, retrieve, table_cells
from search.store import load


def run():
    failures = []
    total = 0
    for source, _ in load():
        cells = table_cells(source)
        if not cells:
            continue
        key = cells[0].partition(":")[2].strip()
        for cell in cells[1:]:
            field = cell.partition(":")[0].removesuffix(" (INR)")
            query = (
                f"What is the {field} limit for {key}?"
                if key.startswith("G")
                else f"How many {field} leaves does a {key} employee get?"
            )
            hits = retrieve(query)
            exact = lookup(query, hits) if hits else None
            total += 1
            if (
                not exact
                or cell not in exact["answer"]
                or hits[0]["chunk_text"] != source["chunk_text"]
                or hits[0]["doc_id"] != source["doc_id"]
            ):
                failures.append(query)
    print(total, "cells checked,", len(failures), "failures", failures[:5])
    assert total == 117 and not failures


if __name__ == "__main__":
    run()
