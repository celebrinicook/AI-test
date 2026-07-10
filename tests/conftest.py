import pytest

# Prevent pytest from collecting Pydantic model classes
# named TestInput, TestCase, TestSuite as test classes.
pytest.register_assert_rewrite("eval_harness.testcase")
