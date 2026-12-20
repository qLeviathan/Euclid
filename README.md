# Euclid

> **Local research workspace.** The GitHub origin is public. Review unpushed changes before sharing them and keep full replication archives out of the results repository. The [results-only summary](publication/README.md) and the [publishing controls](PUBLISHING.md) describe the separate disclosure package.

### Deterministic Hierarchical Memory and Recursive Context Reconstruction

Euclid is an experimental computational architecture investigating how structured memory, ordered token representations and deterministic state transitions can support artificial intelligence systems.

The research examines whether contextual information can be represented, retrieved and recursively reconstructed through explicit mathematical relationships while preserving source identity, token order and computational provenance.

## Reproduce the four-board experiment

On 20 December 2026 three Colorlight i9 boards and one UPduino v3.1 each returned the expected results for **260 test cases covering 257 distinct inputs**. All four agreed on every output. The experiment covers canonicalization, bit-tape append and candidate selection. The host supplied operands and checked the replies.

From the extracted folder, run this offline check with Python 3.11. No boards, external datasets or installed packages are required.

```sh
python -B -S reproduce.py
```

The command checks an ordered byte round trip, a Fibonacci rewrite and the recorded UART bytes. A successful run prints `260 identical result payloads` and `PASS`. See the [reproduction guide](RELEASE_REPRODUCTION.md) for the core test suite and decoded ledger, or the [hardware protocol](hardware/README.md) for new physical runs. The [machine-readable results](hardware/results.json) include the failed 12 MHz UPduino timing trial.

## Research objectives

- Develop hierarchical representations of contextual information.
- Preserve individual token occurrences and their structural relationships.
- Investigate deterministic alternatives to conventional context retrieval.
- Construct recursive continuation mechanisms from observable source states.
- Establish reproducible computational experiments with independently verifiable results.
- Investigate integer-native representations suitable for hardware acceleration.

## Architecture

Euclid represents contextual information through a natural hierarchy:

**Document → Paragraph → Sentence → Token occurrence**

Each occurrence retains its source identity, position and relationship to its parent structure.

Identical states may share a representation without eliminating their distinct occurrences. This separates the representation of information from the frequency and location of its observation.

The architecture distinguishes between complete source memory, contextual retrieval and recursive generation.

## Mathematical formulation

Let a document be an ordered sequence of token occurrences:

D = (t₁, t₂, …, tₙ)

Each occurrence is associated with a source identifier, positional index and hierarchical path.

Context reconstruction operates over these ordered relationships rather than exclusively through learned similarity scores.

The research further investigates integer-native computational representations, including Zeckendorf encoding and Fibonacci-based state transitions, through related experimental integrations.

## Experimental methodology

Experiments are organized around independently measurable properties:

- Exact source reconstruction
- Context retrieval accuracy
- Token continuation accuracy
- Structural information preservation
- Memory and storage complexity
- Computational throughput
- Deterministic execution
- Cross-platform numerical parity

Results distinguish between exact reconstruction, held-out prediction and generalization.

## Reproducibility

The release archive contains the tested source, frozen vectors, wire captures and checksums. Its measured scope is documented in the [reproduction guide](RELEASE_REPRODUCTION.md). Several research objectives remain open.

The reference implementation serves as the computational baseline against which optimized implementations can be evaluated.

## Related research

Euclid has been investigated within the broader CASLO research architecture, including native Fibonacci/Lucas arithmetic, recursive context evolution and bounded FPGA execution.

These integrations constitute separate experimental qualifications and should not be interpreted as evidence of whole-model hardware residency or general language intelligence.

## Research status

Euclid is an ongoing independent research project.

Current investigations focus on mathematical correctness, context representation, recursive inference, computational efficiency and empirical generalization.

Experimental results are reported within their measured scope.

## Author

Marc Castillo

Independent research in computational mathematics, artificial intelligence and hardware-aware architectures.
