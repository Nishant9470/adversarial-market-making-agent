# PDF Requirement Traceability

Source: `VIT X Yubi Assignment  (1).pdf`, four pages, reviewed 2026-12-06.

| PDF requirement | Type | Current status | Evidence / change | Verification evidence |
|---|---|---|---|---|
| Problem 3: Adversarial Market-Making Agent | Mandatory | Implemented | `src/market_maker` | Scenario and benchmark tests |
| README, SUBMISSION, Docker/lock, src, tests | Mandatory | Implemented | repository root | Structure check |
| One-command run under three minutes | Mandatory | Pending measured clean timing | Docker command in README | Clean build/run timing record |
| Strict reproducibility | Mandatory | Pending strengthened Docker workflow | Dockerfile, `uv.lock` | `uv lock --check`, frozen sync, Docker build |
| Invariant verification | Mandatory | Implemented; expanding risk/event validation | tests | pytest |
| Dynamic/adversarial generalization | Mandatory | Simulated implementation | scenarios and benchmarks | OOS, 10x, scenario suite |
| Public URL and frozen SHA before Sunday 5 PM IST | Mandatory external metadata | Blocked on candidate | SUBMISSION placeholders | Candidate-provided values only |
| SUBMISSION <=800 words and prescribed eight sections | Mandatory | Implemented; update after results | SUBMISSION.md | word count check |
| AI audit with genuine AI flaw/fix | Mandatory | Implemented; update for this work | docs audit log | documented test evidence |
| Live tournament | Conditional on undisclosed protocol | Protocol-independent boundary required | adapter module and integration guide | Official SDK/protocol still required |
| 10x bottleneck and remediation | Mandatory write-up | Implemented; profile/record | performance test and docs | workload result |

The PDF states that live opposing-agent evaluation occurs externally. This project can
only test simulated opponents until organizers provide the protocol and runtime contract.
