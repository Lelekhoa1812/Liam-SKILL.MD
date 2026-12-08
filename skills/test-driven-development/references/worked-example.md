# Worked example: a cart total, one slice at a time

Read this when you want to see one full red-green cycle with real output, or to check how a slice should be sized. The commands and output below were run against a small Python project using the standard `unittest` runner.

Feature: a shopping cart with a total. Behaviours, in the order chosen:

1. An empty cart totals zero.
2. The total is the sum of the prices added.
3. (Not shown) a discount code reduces the total, never below zero.

Each behaviour is one slice. Only slice 1 and 2 are walked through here.

## Slice 1: an empty cart totals zero

**Stub first.** The module exists but has no behaviour, so the next failure is an assertion or a missing method, not an import error.

```python
# cart.py
class Cart:
    pass
```

**Red.** One test, through the public interface the caller uses:

```python
# tests/test_cart.py
import unittest

from cart import Cart


class CartTotalTests(unittest.TestCase):
    def test_empty_cart_total_is_zero(self):
        self.assertEqual(Cart().total(), 0)
```

Run the red phase with the recording script (see [SKILL.md](../SKILL.md) for the script's rules):

```text
$ python3 scripts/redgreen.py red --out ./rg -- python3 -m unittest tests.test_cart
RED OK: the command failed with exit code 1 for a behaviour reason. Log: ./rg/red.log
```

The log shows the reason the test failed:

```text
ERROR: test_empty_cart_total_is_zero (tests.test_cart.CartTotalTests.test_empty_cart_total_is_zero)
  File ".../tests/test_cart.py", line 8, in test_empty_cart_total_is_zero
    self.assertEqual(Cart().total(), 0)
AttributeError: 'Cart' object has no attribute 'total'
Ran 1 test in 0.000s
FAILED (errors=1)
```

This is the right reason: the behaviour does not exist yet. A `SyntaxError` or `ModuleNotFoundError` here would mean the test is broken, and the script would refuse the red run.

**Green.** The least code that passes. A constant is correct at this point.

```python
# cart.py
class Cart:
    def total(self):
        return 0
```

```text
$ python3 scripts/redgreen.py green --out ./rg -- python3 -m unittest tests.test_cart
GREEN OK: the command passed after the change (red exit code was 1). Log: ./rg/green.log
```

**Refactor.** Nothing to clean up yet. Do not refactor here just because the code looks thin; the next slice will show what shape is needed.

## Slice 2: the total is the sum of prices

**Red.** Add a second test. Do not touch the first one.

```python
    def test_total_is_sum_of_item_prices(self):
        cart = Cart()
        cart.add(3)
        cart.add(4)
        self.assertEqual(cart.total(), 7)
```

```text
$ python3 scripts/redgreen.py red --out ./rg2 -- python3 -m unittest tests.test_cart
RED OK: the command failed with exit code 1 for a behaviour reason. Log: ./rg2/red.log
```

The recorded failure: `AttributeError: 'Cart' object has no attribute 'add'`. The behaviour is absent, so the red is valid. Note that this slice needs a new method, and the script's red gate does not care which name is missing; the agent must read the log to confirm the reason.

**Green.** Now the constant is not enough. The minimum that passes both tests:

```python
class Cart:
    def __init__(self):
        self._prices = []

    def add(self, price):
        self._prices.append(price)

    def total(self):
        return sum(self._prices)
```

The first test still passes because an empty list sums to zero. Had the code kept `return 0`, the second test would have failed: that is why the second test exists. Two examples that pin different outputs force the general solution.

**Refactor.** Both tests are green, so tidy now: nothing is duplicated, names are clear, and the test file reads as a list of behaviours. Run the full suite after any refactor step.

## Checking the work at the end

- Each behaviour on the list has a test that was red for the right reason and then green.
- Run the whole suite once more, not just the last test.
- Say in the report what was not covered, for example the discount rule if it was not reached.

## Common slips in this example

- Writing the discount test (slice 3) during slice 1 "to save time". Those tests are written against code that does not exist yet and tend to assert the design you guessed. Write them when their slice starts.
- Making slice 1 red by deleting `class Cart` entirely. The `NameError` or `ImportError` that follows is not a behaviour failure, and the script refuses it.
- Writing `add` and `total` in one green step with no red for `add`. That is a horizontal step: the code for a behaviour that no test has asked for yet.
