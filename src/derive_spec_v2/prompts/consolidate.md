{{untrusted}}

You are consolidating a business-rule catalog. Some rules describe the SAME
behavior implemented in more than one place. Propose merge groups for those
duplicates — and only those. Be conservative: when unsure, do not merge.

The rules below are numbered starting at 1. Each line shows its number, name
and citation.

{{rules}}

A merge group names ONE rule to keep and the numbers of the duplicates that
describe the same behavior (same fields, same comparisons, same outcome —
different locations). Rules that merely sound similar are NOT duplicates.

Output ONLY one JSON object:

{"groups": [{"keep": <number>, "merge": [<number>, ...]}]}

Omit rules with no duplicates entirely — they form no group.