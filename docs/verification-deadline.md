# Bounded verification process rehearsal

The fixed synthetic child-process harness uses a monotonic deadline (maximum 30 seconds), polls for cancellation, terminates a hung direct child, and bounds the final reap to two seconds. It discards late results and passes no identity data, URLs, credentials or arbitrary commands. It requires an ordinary Python interpreter; frozen desktop packaging is deliberately unsupported for this harness. Regression tests exercise completion, failure, hangs, cancellation and invalid inputs.

The deadline is not a strict wall-clock bound on process creation, a blocking authorization guard or OS termination. It is not a process-tree sandbox. No actual DNS/HTTPS operation or scheduler is wired to this harness. Production deadline enforcement, authenticated worker integration and Windows-native tests remain outstanding.
