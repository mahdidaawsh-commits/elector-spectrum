# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import hashlib
import html
import json
import re

from genlayer import *


ARCHIVES = "https://www.archives.gov/electoral-college/allocation"
CENSUS = "https://www.census.gov/data/tables/time-series/dec/apportionment-data-text.html"
TOTAL = 538
QUOTA = 270
DC = "District of Columbia"
STATES = tuple("""Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|
Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|
Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|
Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|
Wisconsin|Wyoming""".replace("\n", "").split("|"))
JURISDICTIONS = frozenset((*STATES, DC))
TABLE = r"<table\b[^>]*>(.*?)</table\s*>"
ROW = r"<tr\b[^>]*>(.*?)</tr\s*>"
CELL = r"<t[dh]\b[^>]*>(.*?)</t[dh]\s*>"


def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def _text(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", markup)).split())


def _download(url: str) -> str:
    response = gl.nondet.web.get(url)
    if response.status != 200 or len(response.body) > 600_000:
        raise gl.vm.UserError("Official apportionment source unavailable")
    try:
        return response.body.decode("utf-8")
    except UnicodeError:
        raise gl.vm.UserError("Official apportionment source is not UTF-8")


def _archives(markup: str) -> dict:
    if "based on the 2020 Census" not in _text(markup):
        raise gl.vm.UserError("National Archives allocation cycle mismatch")
    candidates = []
    for table in re.findall(TABLE, markup, re.I | re.S):
        votes = {}
        for cell in re.findall(CELL, table, re.I | re.S):
            match = re.fullmatch(r"([A-Za-z ]+)\s*[-–—]\s*([0-9]{1,2}) votes", _text(cell))
            if match is None or match[1].strip() not in JURISDICTIONS:
                continue
            name = match[1].strip()
            if name in votes:
                raise gl.vm.UserError("Duplicate National Archives allocation")
            votes[name] = int(match[2])
        if set(votes) == JURISDICTIONS:
            candidates.append(votes)
    if len(candidates) != 1 or sum(candidates[0].values()) != TOTAL or candidates[0][DC] != 3:
        raise gl.vm.UserError("Expected every National Archives allocation")
    return candidates[0]


def _census(markup: str) -> dict:
    candidates = []
    for table in re.findall(TABLE, markup, re.I | re.S):
        rows = [[_text(cell) for cell in re.findall(CELL, row, re.I | re.S)] for row in re.findall(ROW, table, re.I | re.S)]
        headings = [row for row in rows if len(row) >= 2 and row[0] == "State or Region" and row[1] == "2020 Census"]
        if not headings:
            continue
        seats = {}
        state = None
        for row in rows:
            if not row:
                continue
            if row[0] in STATES:
                state = row[0]
            if state is not None and len(row) >= 2 and row[0] == "Number of Seats":
                if state in seats or re.fullmatch(r"[0-9]{1,2}", row[1]) is None:
                    raise gl.vm.UserError("Invalid Census apportionment row")
                seats[state] = int(row[1])
                state = None
        if len(seats) == len(STATES) and sum(seats.values()) == 435 and all(seats.values()):
            candidates.append(seats)
    if len(candidates) != 1:
        raise gl.vm.UserError("Expected the complete 2020 Census House apportionment")
    return {DC: 3, **{name: seats + 2 for name, seats in candidates[0].items()}}


def _coefficients(weights: dict) -> dict:
    # Coefficient [size][votes] in the product of (1 + x*y^weight) for all blocs.
    matrix = [[0] * (TOTAL + 1) for _ in range(len(weights) + 1)]
    matrix[0][0] = 1
    max_votes = 0
    for used, weight in enumerate(weights.values(), 1):
        for size in range(used, 0, -1):
            previous, current = matrix[size - 1], matrix[size]
            for votes in range(max_votes + 1):
                if previous[votes]:
                    current[votes + weight] += previous[votes]
        max_votes += weight
    histogram = [sum(column) for column in zip(*matrix)]
    by_size = [sum(row[QUOTA:]) for row in matrix]
    return {"coalitions_by_weight": histogram, "winning_by_size": by_size,
            "winning_coalitions": sum(by_size), "tied_coalitions": histogram[QUOTA - 1],
            "smallest_winning_size": next(size for size, count in enumerate(by_size) if count)}


class ElectorSpectrum(gl.Contract):
    packed_profile: str

    def __init__(self):
        self.packed_profile = ""

    @gl.public.write
    def compile(self) -> dict:
        if self.packed_profile:
            raise gl.vm.UserError("Spectrum already compiled")

        def observe():
            archive = _archives(_download(ARCHIVES))
            reconstructed = _census(_download(CENSUS))
            if archive != reconstructed:
                raise gl.vm.UserError("Census and National Archives allocations disagree")
            weights = dict(sorted(archive.items()))
            digest = hashlib.sha256(_canonical(weights).encode("ascii")).hexdigest()
            return _canonical({"census_year": 2020, "total": TOTAL, "quota": QUOTA, "weights": weights,
                               "evidence_sha256": digest, "sources": [ARCHIVES, CENSUS], **_coefficients(weights)})

        def validate(leader):
            if not isinstance(leader, gl.vm.Return):
                return False
            try:
                return observe() == leader.calldata
            except gl.vm.UserError:
                return False

        self.packed_profile = gl.vm.run_nondet_unsafe(observe, validate)
        return json.loads(self.packed_profile)

    @gl.public.view
    def profile(self) -> dict | None:
        return json.loads(self.packed_profile) if self.packed_profile else None

    @gl.public.view
    def count_band(self, lower: u32, upper: u32) -> u64 | None:
        profile = self.profile()
        if profile is None or lower > upper or upper > TOTAL:
            return None
        return u64(sum(profile["coalitions_by_weight"][lower:upper + 1]))

    @gl.public.view
    def pivotal(self, jurisdiction: str, quota: u32) -> dict | None:
        profile = self.profile()
        if profile is None or not 1 <= quota <= TOTAL or jurisdiction not in profile["weights"]:
            return None
        weight = profile["weights"][jurisdiction]
        # Exact division by the bloc's binomial (1 + y^weight).
        without = []
        for votes, count in enumerate(profile["coalitions_by_weight"][:quota]):
            without.append(count - (without[votes - weight] if votes >= weight else 0))
        pivotal = sum(without[max(0, quota - weight):])
        return {"weight": weight, "quota": quota, "pivotal_coalitions": pivotal,
                "coalitions_without_jurisdiction": 1 << (len(profile["weights"]) - 1)}
