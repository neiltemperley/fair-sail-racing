"""Schema"""
from __future__ import annotations

from .excel.specs.base import CodeSpec

CODE_SPECS: dict[str, CodeSpec] = {
    # ==============================================================
    # Codes invented by Neil Temperley:
    "HER": CodeSpec("HER",
                    full_name="Handicap Establishment Race",
                    description="Race used to establish a valid handicap where the handicap used is not yet valid.",
                    is_RRS=False),          # Neil Temperley's invention.
    "NR": CodeSpec("NR",
                   full_name="Not Registered",
                   description="Boat raced but is was registered for this series, e.g. visitor. Scored like DNC.",
                   is_RRS=False),
    # ==============================================================
    # Racing Rules Sailing Codes RRS 2025-28
    "DNC": CodeSpec("DNC",
                    full_name="Did Not Compete",
                    description="Did not start; did not come to the starting area."),
    "DNS": CodeSpec("DNS",
                    full_name="Did Not Start",
                    description="Did not start (other than DNC and OCS)."),
    "OCS": CodeSpec("OCS",
                    full_name="On Course Side",
                    description="Did not start correctly; on the course side of the starting line at her starting signal and failed to start, or broke rule 30.1."),
    "ZFP": CodeSpec("ZFP",
                    full_name="Z Flag Penalty",
                    description="20% penalty under RRS rule 30.2."),
    "UFD": CodeSpec("UFD",
                    full_name="U Flag Disqualified",
                    description="Disqualification under RRS rule 30.3."),
    "BFD": CodeSpec("BFD",
                    full_name="Black Flag Disqualified",
                    description="Disqualification under RRS rule 30.4."),
    "SCP": CodeSpec("SCP",
                    full_name="Scoring Penalty",
                    description="Scoring Penalty imposed."),
    "NSC": CodeSpec("NSC",
                    full_name="Not Sailed Course",
                    description="Did not sail the course (other than DNC, DNS, OCS and DNF)."),
    "DNF": CodeSpec("DNF",
                    full_name="Did Not Finish",
                    description="Did not finish."),
    "RET": CodeSpec("RET",
                    full_name="Retired",
                    description="Retired."),
    "DSQ": CodeSpec("DSQ",
                    full_name="Disqualified",
                    description="Disqualification."),
    "DNE": CodeSpec("DNE",
                    full_name="Disqualified, Not Excludable",
                    description="Disqualification that is not excludable."),
    "RDG": CodeSpec("RDG",
                    full_name="Redress Given",
                    description="Redress given."),
    "DPI": CodeSpec("DPI",
                    full_name="Discretionary Penalty Imposed",
                    description="Discretionary penalty imposed."),
}                               # yapf: disable

def scoring_codes(is_RRS_only: bool = False) -> list[str]:
    """
    :param is_RRS_only: If True only Racing Rules of Sailing standard codes.
    :returns: list of scoring code abbreviations
    """
    if is_RRS_only:
        return [
            codespec.code for codespec in CODE_SPECS.values()
            if codespec.is_RRS
        ]
    else:  # all
        return [codespec.code for codespec in CODE_SPECS.values()]


def scoring_code_help(cs: CodeSpec) -> str:
    return f'{cs.code} = {cs.full_name}. {cs.description}'
