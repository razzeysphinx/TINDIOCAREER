from app import intelligence as ai,learned_match as learned
from app.ats_transport import endpoint
import pytest

def test_learned_signal_is_bounded_and_conflicts_preserved():
    p=ai.profile_data(skills="python,sql",roles="Data analyst",not_held="kubernetes")
    job=ai.job_data("Reporting analyst",required="sql",geo="compatible")
    m=learned.match(p,job)
    assert 0<=m["semantic_score"]<=100 and 0<=m["score"]<=100
    assert m["required_matched"]==["sql"] and m["rule_score"]==ai.match(p,job)["score"]
    blocked=learned.match(p,ai.job_data("Data analyst",required="kubernetes",geo="conflict"))
    assert blocked["tier"]=="conflict" and blocked["conflicts"]
    assert learned.match(ai.profile_data(),job)["semantic_score"] is None
    assert learned.match(p,job)==m

def test_fixed_board_endpoints():
    assert endpoint("greenhouse","example")=="https://boards-api.greenhouse.io/v1/boards/example/jobs"
    assert endpoint("lever","example").startswith("https://api.lever.co/v0/postings/example?")
    assert endpoint("ashby","example")=="https://api.ashbyhq.com/posting-api/job-board/example"
    for bad in ("https://example.test","../other","example?token=x","a/b"):
        with pytest.raises(ValueError): endpoint("lever",bad)
