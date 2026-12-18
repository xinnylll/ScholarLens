# Import semantics after the third batch

The third batch at `5e16900` remains frozen, with its own [run ledger](../../runs/paired-20261219-r3/). Its Planner requested clarification about whether the article-level team size counts all authorship entries. This behavior is reasonable given the old dictionary. The source import already answers the question.

Update only the shared data dictionary in `engine/data.py` after archiving the scores. Describe the row identity and aggregation grain of all five tables, the treatment of unavailable identifiers, and the direction of references. Use the exact data transformations in `scripts/fetch.py` and `engine/data.py` as the source of truth. Exclude question examples, expected values, SQL, model answers and visualization choices. The harness and direct context both receive the dictionary.

Check the distinction with repeated identities, unresolved author IDs, repeated affiliations, an empty byline list and external references on synthetic inputs. Recompute every paper's raw and distinct author counts from the snapshot. Verify delivery of the same definitions to Planner, Analyst, Reviewer and the direct arm. This is a post-study engineering check. It cannot demonstrate that the next live answer will pass and does not change any historical score. No more charged requests in this study.
