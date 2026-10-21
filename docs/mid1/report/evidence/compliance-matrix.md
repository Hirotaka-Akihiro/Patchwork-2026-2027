# Mid-1 Requirements and Submission Check

## Current Revision, 21 October 2026

Current machine checks: `document-audit.json`, `diagram-verification.json` and
`teacher-review-verification.json`; current code checks: `quality-teacher-review.json`.
The report retains ten chapters, six appendices and the template headings, with
seven tabular use cases and independently testable module requirements. Its
99-word/five-sentence abstract and one-page summary satisfy the handbook limits.
Current E1/context measurements are reproduced; held-out aggregates are checked
from stored rows without claiming a new held-out execution. The current suite
passes 257 tests. Runtime source and dependency lockfiles are unchanged.
Signature, contribution and meeting-record gaps remain explicit. Older dated
preparation notes below describe their original verification, not this revision.

Authority: BS-FYP-Handbook-2026_DRAFT.pdf; idea-selection guide; supplied Mid-1
assessment rubric; F26_FYP1_Mid_Report_LaTeX_Complete.zip/PDF.
Higher-priority handbook formatting overrides conflicting template comments.

| Requirement | Report implementation / result |
|---|---|
| Total page count | No fixed total page requirement found. The supplied example's 56 pages is not a required target |
| Official structure | All ten chapters, all six named appendices, front matter, contents, lists and references retained |
| Executive summary | Rendered length checked in document-audit.json; must be 1-2 pages |
| Abstract | Handbook 50-125 words and 3-5 sentences, overriding template's 150-200-word comment |
| Page and margins | A4; top 1.5 in, bottom 1 in, left 2 in, right 1 in |
| Fonts | Times New Roman body 11 pt; title 26 pt bold; subtitle 20 pt bold; Arial headings 16/14/13 pt with level-three bold italic |
| Spacing | 1.5 line spacing, 6 pt paragraph spacing |
| Pagination | Unnumbered cover; roman front matter; Arabic introduction onward; top-right page numbering; first chapter/section-page headers suppressed |
| Headers | Odd report title; even chapter title; no footer page number |
| References | Alphabetical first-author ordering; explicit in-text citations; no unused placeholder bibliography |
| Form 3 rubric | Vision/CCP Ch1-2; feedback Ch3/AppA; requirements Ch4/AppB; design Ch5/AppE; implementation Ch6; testing Ch7/AppC; process/tool disclosure Ch8/AppD/F; remaining plan Ch9 and conclusion Ch10 |
| Authenticity | Current cd3ca9c and stored 8942ddb measurements separated from older eff509d; M3-M5 not falsely marked implemented |
| Test/traceability evidence | Fresh 249 tests and checks; exact E1/context measurements; held-out limitations and partial FR-3 disclosed |
| Proposal actions | All P1-P3 from team-maintained register included; F1-F7 not misattributed as committee feedback |
| Individual evidence | Defense names/IDs/assignments included; completed personal ownership not invented |
| External/GenAI disclosure | Development-evidence chapter, preparation disclosure, dependency/AI-log addenda |
| Signatures | Blank fields for actual student and supervisor signatures; requires human completion |
| Weekly meetings | Missing records explicitly identified; no fabricated meeting dates or approvals |
| Form 10 disposition/owners/dates | Unrecorded fields identified; requires authentic confirmation |
| Supervisor acceptance/live demo | Not performed or implied by automated preparation |

The content and layout can be prepared from the repository; missing signatures,
authentic meeting records, member confirmation and panel dispositions cannot be
truthfully manufactured. Therefore the package is a completed technical report
with explicitly outstanding administrative submission requirements, not a claim
of unconditional institutional acceptance.

Template adaptations: XeLaTeX/fontspec for exact installed fonts; A4/handbook
margins; 11 pt body; numeric natbib compatibility with manually alphabetized
references; one contents page sequence (no duplicate title-macro TOC); populated
metadata; xurl/hyperlinks; report-specific figures. No template placeholder
content is retained as report prose.

Revision checked 13 October 2026: fixed asymmetric page geometry (left 2 in,
right 1 in on both odd and even pages), exact 11 pt normal text, Arial list
headings, separate front-matter lists, and concise prose. All required template
headings and cited measurement values are retained. Rendered checks are saved
in document-audit.json; the executive summary occupies one page.

Accuracy revision, 13 October: baseline cd3ca9c is explicitly distinguished
from main's eff509d implementation. Stored held-out metrics/intervals are
recomputed without claiming a fresh full run or a pass/fail gate. Required
headings remain unchanged. Following the user's subsequent instruction,
standard UML figures based on official Internet sources now fill the four
diagram spaces. Component dependencies and planned scope are distinguished;
the record model matches the baseline and qualifies endpoint IDs by graph.
Editable sources/provenance and validation are retained under diagrams/ and
evidence/diagram-verification.json.
