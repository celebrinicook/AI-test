"""JUnit XML reports for CI systems."""

from __future__ import annotations

from xml.etree.ElementTree import Element, SubElement, tostring

from eval_harness.model.result import SuiteResult


def generate_junit_xml(result: SuiteResult) -> str:
    """Turn an evaluation suite into a JUnit-compatible XML document."""
    suite = Element(
        "testsuite",
        {
            "name": result.suite_name,
            "tests": str(result.total_count),
            "failures": str(result.total_count - result.passed_count),
            "time": f"{result.total_latency_ms / 1000:.3f}",
        },
    )
    for case in result.case_results:
        testcase = SubElement(
            suite,
            "testcase",
            {
                "name": case.case_name,
                "classname": result.suite_name,
                "time": f"{(case.latency_ms or 0.0) / 1000:.3f}",
            },
        )
        output = SubElement(testcase, "system-out")
        output.text = case.actual_output
        if not case.passed:
            failure = SubElement(testcase, "failure", {"message": "Evaluation threshold not met"})
            failure.text = "\n".join(
                f"{item.evaluator_type}: {item.score:.2f} < {item.threshold:.2f}; {item.reason}"
                for item in case.eval_results
                if not item.passed
            )
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(suite, encoding="unicode")
