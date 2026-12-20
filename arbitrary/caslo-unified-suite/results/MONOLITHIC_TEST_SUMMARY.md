# CASLO Monolithic Release Test Summary

Release: **0.12.0-monolith**

All current release tests passed as three bounded gates:

- Gate A — monolithic controller + M-2C+ + FM + typed/recur QA: **23 passed**
- Gate B — algebra + memory + generation + tensor + parity: **16 passed**
- Gate C — long-context + audit + canonicalizer + protocol + runtime + scheduler + semantic retrieval + replay + Zeckendorf: **16 passed**

Total: **55 passed, 0 failed**.

The convenience `scripts/run_monolith_proof.sh` performs all three gates plus benchmark regeneration. In this tool runtime, a single invocation exceeds the per-call execution window after the first two test blocks, so the release verdict is based on the three separately completed bounded gates rather than treating the shell timeout as a model failure or a completed monolithic PASS.

Additional gates:

- multi-step math programs: **8/8 unit vs zeck_chunk semantic parity**
- sealed model reload: mmap compiled pack + compiled relation store; no FM/relation rebuild on request path
- byte-tokenizer sealed-bundle test: PASS
- W<=64 FPGA work-packet bound test: PASS
