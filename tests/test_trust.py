def test_grader_trust_all_cases():
    from por.trust import main
    assert main() == []
