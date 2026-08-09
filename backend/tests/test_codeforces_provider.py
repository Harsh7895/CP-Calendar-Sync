from app.providers.codeforces import CodeforcesProvider


def test_infer_contest_type_educational():
    assert CodeforcesProvider._infer_contest_type("Educational Codeforces Round 170") == "educational"


def test_infer_contest_type_unrated():
    assert CodeforcesProvider._infer_contest_type("April Fools Day Contest 2026") == "unrated"


def test_infer_contest_type_rated_default():
    assert CodeforcesProvider._infer_contest_type("Codeforces Round 1071 (Div. 2)") == "rated"
