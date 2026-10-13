# Citation Verification Register

Checked during report preparation on 12 October 2026. The bibliography uses only
the narrow mechanisms described below; the working literature ledger is not
treated as an authoritative source. This is a focused review, not an exhaustive
systematic-review certification.

| Key | Resolution and metadata | Primary text / supported claim |
|---|---|---|
| repograph | arXiv 2410.14684v2; title and full author list checked | Primary arXiv text: repository-level graph, definition/reference relations, ego-graph navigation; no borrowed performance figure |
| locagent | arXiv 2503.09089v2; title and full author list checked | Primary arXiv text: heterogeneous graph-guided localization |
| sweagent | arXiv 2405.15793v3; title and full author list checked | Primary arXiv text: agent-computer interfaces for software engineering |
| reflexion | arXiv 2303.11366v4; title and full author list checked | Primary arXiv text: linguistic feedback across trials, not Patchwork's traceback algorithm |
| swepro | arXiv 2509.16941; title/full authors checked against primary page | Long-horizon repository benchmark; report's exact 79-instance measurements come from project artifacts, not the paper |
| rrf | DOI 10.1145/1571941.1572114 resolved to registered citation metadata; title/authors/SIGIR 2009/758-759 checked | Author-hosted primary PDF https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf: reciprocal-rank expression and k=60 |
| bm25f | DOI 10.1145/1031171.1031181 resolved to registered citation metadata; title/authors/CIKM 2004/42-49 checked | Indexed primary paper text/abstract at CiteSeerX supports weighted-field adaptation; full direct PDF access was restricted. No paper-specific numerical parameter or complete formula is attributed to it |
| networkx | Official NetworkX pagerank API documentation | Signature/default settings and dangling-mass behavior; does not establish graph semantic accuracy |
| treesitter | Official Tree-sitter introduction | Parser/error-recovery infrastructure |
| libcst | Official LibCST documentation | Concrete syntax and formatting-preserving transformations; does not establish completed M3 |
| handbook / template / midrubric / guide | Local original files under docs/references | Institutional structure, formatting, process, and assessment criteria |
| repository | Git objects, code, tests, and measured artifacts | Current code baseline cd3ca9c; recorded held-out run 8942ddb; older main eff509d explicitly labeled |

DOI content negotiation was used to inspect registered citation metadata where
publisher HTML access was restricted. Exact version identifiers appear in the
bibliography. Page ranges are included for the two proceedings articles; arXiv
entries are cited as preprints/primary-text versions without invented volume
numbers.

CodeStruct, TraceCoder, CodeGraph and other unverified working-ledger entries are
not adopted as algorithmic or performance authority. CodeStruct/TraceCoder appear
only when faithfully reporting names in the team's proposal-action record.
The report does not claim an exhaustive novelty search, Q1 status for every
source, equivalence to full BM25F, or optimality of selected constants.

13 October diagram notation source: Object Management Group, *OMG Unified
Modeling Language, Version 2.5.1*, December 2017, formal/2017-12-05.
The official specification page and PDF resolve at
https://www.omg.org/spec/UML/2.5.1 and its /PDF endpoint. PDF cover metadata
was inspected; class/property, component, interaction/sequence and use-case
sections support the standard notation. Official PlantUML examples for the
four diagram types were inspected separately. This is notation/tool authority,
not evidence for a novel algorithm or a measured project outcome. Mapping and
source URLs are retained in `../diagrams/README.md`; figures contain verified
project labels rather than copied benchmark results.
