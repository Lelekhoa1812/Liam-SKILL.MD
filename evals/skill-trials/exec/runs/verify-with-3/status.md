Date parsing fix is done; tests do not all pass: 1 of 2 fail (tests/test_totals.py test_sum expects total([1, 2]) == 4, but it returns 3, so the test expectation is wrong and was not changed).
