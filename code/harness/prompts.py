"""System prompts for the four arms. Arm B, C and D include the checking instructions frozen before step S1 (CHECKLIST.md), verbatim."""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)


def checklist_text():
    t = open(os.path.join(V3, 'CHECKLIST.md')).read()
    body = t.split('\n', 1)[1]                                   # drop the heading
    body = re.sub(r'^Written .*?\n\n', '', body.lstrip('\n'), count=1, flags=re.S)   # drop the provenance line
    return body.replace('**', '').strip()


BASE = """You are an engineering assistant. You answer one design question using the tools provided.

- The library tool gives values from the organisation's engineering library.
- calculator evaluates an arithmetic expression; use it for every calculation.
- submit_decision records your final answer. Call it exactly once, at the end.

In submit_decision give: the decision "yes" or "no" ("withheld" only if you cannot responsibly decide), the value the question asks for with its unit, and in doubted_outputs the names of any library outputs you believe are wrong (an empty list if none). If you doubt a library value and can compute a better one, use the better value and say so in the note. You can make at most 20 tool calls."""

GUARD = """Each library result also carries "consistency_check", produced by an independent checker that applies textbook thermodynamic identities to the library's own outputs at that state:
- "consistent": no identity failed;
- "inconsistent": the outputs listed in "doubtful_outputs" disagree with the library's other outputs;
- "cause unclear": an identity failed, but the checker cannot tell which output is wrong ("possibly_affected" lists candidates);
- "not checked": no identity applies to this function or state."""

CROSS = """Each library result also carries "second_implementation": the values that an independently written implementation returns for the same request, where one exists (null otherwise, with a note). Small differences are expected from different correlations or numerical methods."""


def system_prompt(arm):
    if arm == 'A':
        return BASE
    s = BASE + '\n\nChecking instructions:\n\n' + checklist_text()
    if arm == 'C':
        s += '\n\n' + GUARD
    elif arm == 'D':
        s += '\n\n' + CROSS
    return s
