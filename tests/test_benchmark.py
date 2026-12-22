from skillflywheel.benchmark import savings


def test_savings_rejects_missing_and_zero_baseline() -> None:
    assert savings(None, 10) is None
    assert savings(0, 10) is None
    assert savings(100, 25) == 0.75
