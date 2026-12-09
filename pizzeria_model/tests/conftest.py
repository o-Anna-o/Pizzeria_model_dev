from journal import logger

def pytest_collection_modifyitems(items):
    import pytest
    for item in items:
        if not any(item.get_closest_marker(k) for k in ("experiment","integration")):
            item.add_marker(pytest.mark.unit)

def pytest_runtest_logreport(report):
    if report.when=="call" or report.failed:
        logger("tests").info("%s %s %s",report.nodeid,report.outcome,report.longrepr or "")

