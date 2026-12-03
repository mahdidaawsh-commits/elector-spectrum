import re

import pytest


ARCHIVES = "https://www.archives.gov/electoral-college/allocation"
CENSUS = "https://www.census.gov/data/tables/time-series/dec/apportionment-data-text.html"
WEIGHTS = {
    "Alabama": 9, "Alaska": 3, "Arizona": 11, "Arkansas": 6, "California": 54, "Colorado": 10,
    "Connecticut": 7, "Delaware": 3, "District of Columbia": 3, "Florida": 30, "Georgia": 16,
    "Hawaii": 4, "Idaho": 4, "Illinois": 19, "Indiana": 11, "Iowa": 6, "Kansas": 6, "Kentucky": 8,
    "Louisiana": 8, "Maine": 4, "Maryland": 10, "Massachusetts": 11, "Michigan": 15, "Minnesota": 10,
    "Mississippi": 6, "Missouri": 10, "Montana": 4, "Nebraska": 5, "Nevada": 6, "New Hampshire": 4,
    "New Jersey": 14, "New Mexico": 5, "New York": 28, "North Carolina": 16, "North Dakota": 3,
    "Ohio": 17, "Oklahoma": 7, "Oregon": 8, "Pennsylvania": 19, "Rhode Island": 4,
    "South Carolina": 9, "South Dakota": 3, "Tennessee": 11, "Texas": 40, "Utah": 6, "Vermont": 3,
    "Virginia": 13, "Washington": 12, "West Virginia": 4, "Wisconsin": 10, "Wyoming": 3,
}


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/elector_spectrum.py", sdk_version="v0.2.16")


def archive_page(weights, marker="based on the 2020 Census"):
    cells = "".join(f"<td><p>{name} - {votes}&nbsp;votes</p></td>" for name, votes in weights.items())
    return f"<p>The allocations below are {marker}.</p><table><tr>{cells}</tr></table>"


def census_page(weights, selected_year="2020"):
    rows = "".join(f"<tr><th colspan='3'>{name}</th></tr><tr><td>Number of Seats</td><td>{votes - 2}</td><td>2</td></tr>"
                   for name, votes in weights.items() if name != "District of Columbia")
    return f"<table><tr><th>State or Region</th><th>{selected_year}<br>Census</th><th>2010 Census</th></tr>{rows}</table>"


def provide(vm, archive=None, census=None):
    vm.clear_mocks()
    for url, body in ((ARCHIVES, archive if archive is not None else archive_page(WEIGHTS)),
                      (CENSUS, census if census is not None else census_page(WEIGHTS))):
        vm.mock_web(re.escape(url), {"status": 200, "body": body.encode()})


def subset_polynomial(weights):
    result = [1]
    for weight in weights:
        expanded = [0] * (len(result) + weight)
        for votes, count in enumerate(result):
            expanded[votes] += count
            expanded[votes + weight] += count
        result = expanded
    return result


def test_all_coalition_totals_and_majority_counts(direct_vm, contract, direct_bob):
    assert contract.profile() is None and contract.count_band(0, 538) is None
    provide(direct_vm)
    with direct_vm.prank(direct_bob):
        record = contract.compile()
    assert direct_vm.run_validator() is True and contract.profile() == record
    counts = subset_polynomial(WEIGHTS.values())
    assert record["weights"] == WEIGHTS and record["coalitions_by_weight"] == counts
    assert counts == counts[::-1] and sum(counts) == 2**51
    assert contract.count_band(269, 269) == record["tied_coalitions"] == counts[269]
    assert contract.count_band(270, 538) == record["winning_coalitions"] == sum(record["winning_by_size"])
    assert 2 * record["winning_coalitions"] + record["tied_coalitions"] == 2**51
    greedy_weight = 0
    for size, weight in enumerate(sorted(WEIGHTS.values(), reverse=True), 1):
        greedy_weight += weight
        if greedy_weight >= 270:
            assert size == record["smallest_winning_size"]
            break
    with direct_vm.expect_revert("Spectrum already compiled"):
        contract.compile()


def test_pivots_agree_with_an_independent_excluded_polynomial(direct_vm, contract):
    provide(direct_vm)
    contract.compile()
    for name in ("California", "Alabama", "District of Columbia"):
        excluded = subset_polynomial(weight for state, weight in WEIGHTS.items() if state != name)
        for quota in (1, 270, 538):
            expected = sum(excluded[max(0, quota - WEIGHTS[name]):quota])
            assert contract.pivotal(name, quota) == {"weight": WEIGHTS[name], "quota": quota,
                                                   "pivotal_coalitions": expected, "coalitions_without_jurisdiction": 2**50}
    assert contract.pivotal("Unknown", 270) is None
    assert contract.pivotal("Alabama", 539) is None
    assert contract.count_band(270, 269) is None


def test_validator_requires_exact_weights_when_totals_match(direct_vm, contract):
    provide(direct_vm)
    contract.compile()
    reversed_weights = dict(reversed(list(WEIGHTS.items())))
    provide(direct_vm, archive_page(reversed_weights), census_page(reversed_weights))
    assert direct_vm.run_validator() is True
    changed = {**WEIGHTS, "Alabama": 10, "Texas": 39}
    provide(direct_vm, archive_page(changed), census_page(changed))
    assert direct_vm.run_validator() is False


def test_disagreement_cannot_publish_and_can_retry(direct_vm, contract):
    provide(direct_vm, census=census_page({**WEIGHTS, "Alabama": 10, "Texas": 39}))
    with direct_vm.expect_revert("Census and National Archives allocations disagree"):
        contract.compile()
    assert contract.profile() is None
    provide(direct_vm)
    assert contract.compile()["weights"] == WEIGHTS


@pytest.mark.parametrize("source,expected", [
    ("incomplete", "Expected every National Archives allocation"),
    ("cycle", "National Archives allocation cycle mismatch"),
    ("census year", "Expected the complete 2020 Census House apportionment"),
])
def test_wrong_source_window_or_incomplete_table_fails(direct_vm, contract, source, expected):
    if source == "incomplete":
        provide(direct_vm, archive=archive_page({name: votes for name, votes in WEIGHTS.items() if name != "Texas"}))
    elif source == "cycle":
        provide(direct_vm, archive=archive_page(WEIGHTS, "based on the 2010 Census"))
    else:
        provide(direct_vm, census=census_page(WEIGHTS, selected_year="2010"))
    with direct_vm.expect_revert(expected):
        contract.compile()
    assert contract.profile() is None
