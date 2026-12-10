from scripts.w03_evaluate import evaluate
def test_synthetic_evaluation():
    rows=evaluate()
    assert sum(x["pairs"] for x in rows)>=50
    assert sum(x["conflicts_in_top10"] for x in rows)==0
    # Directional authored benchmark, not a claim of representative accuracy.
    assert sum(x["local_p10"] for x in rows)>=sum(x["baseline_p10"] for x in rows)
