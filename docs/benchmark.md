# Measuring repetition in a status recording

Run `python -m examples.benchmark` from the repository root after installation. The script builds a 12-second 640 × 320 MP4 at 10 fps. A red rectangle moves as the status changes from BUILD to TEST to READY at 0, 4 and 8 seconds. The converter samples once per second. The test checks all three labels and timestamps.

| Representation | cl100k_base tokens |
|---|---:|
| Repeating extracted state each sampled second | 560 |
| Change timeline | 146 |

The observed reduction was 73.9% on this synthetic example using Python 3.12, OpenCV 4.14 and tiktoken 0.14. [Inspect the output](../examples/build.vqmd). Encoding, OCR and platform differences can change results.

The baseline reconstructs one palette, one OCR result and one track for each sample from the extracted timeline. It is specific to this single-track fixture. It cannot reveal a missed event between samples. These counts compare two text representations. They do not measure native video tokens, MarkItDown performance, preprocessing cost or general question-answering accuracy.

For a head-to-head evaluation, hold questions, answer model and source files constant. Compare VQMD to a transcript, a frame-by-frame captioner and MarkItDown with its video backend. Report extraction latency, peak memory, total API cost, input tokens, missed short events and held-out answer accuracy per source. Keep the test questions separate from the selection checks.
