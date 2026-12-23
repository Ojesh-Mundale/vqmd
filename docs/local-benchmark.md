# Where VQMD saves tokens

Across eight controlled Chromium recordings of Python documentation, VQMD used **4,092 tokens** in total. Plain Markdown describing each sampled frame used **11,088**. Both outputs contained every one of the 21 tested module-name occurrences across files. The **63.1% reduction** applies to this particular workload at approximately one frame per second. These recordings show static pages with pauses. Shorter pauses or a different sampling rate can change the result.

On three other video clips, VQMD used **13.7% more** tokens than the same baseline. Tracking losses, IDs and repeated changes cost space. On 40 PDF pages VQMD used 25.7% fewer tokens than local Microsoft MarkItDown but matched 36 fewer reference words. Plain PDF text was shortest. For one-off images and screenshots the structured records also cost extra tokens.

[Per-file measurements](../vqmd/results.csv) · [Comparison code](../vqmd/compare.py) · [Input recipe](../benchmarks/corpus.py)

## Results

Each output count excludes empty or unsupported conversions. A dash means no comparable output or no ground truth. Milliseconds are medians of elapsed conversion attempts, including failed attempts. They are single-run diagnostics from a shared machine with concurrent workloads, not a speed ranking.

| Group | Method | Outputs / files | Total tokens | Median ms | Matched words |
|---|---|---:|---:|---:|---:|
| clip | VQMD | 3/3 | 1747 | 7409.2 | — |
| clip | Plain Markdown | 3/3 | 1537 | 5382.8 | — |
| clip | MarkItDown | 0/3 | — | 18.4 | — |
| clip | FFmpeg OCR | 3/3 | 97 | 2136.1 | — |
| photo | VQMD | 16/16 | 1231 | 712.7 | — |
| photo | Plain Markdown | 16/16 | 1024 | 733.5 | — |
| photo | MarkItDown | 0/16 | — | 46.2 | — |
| pdf | VQMD | 40/40 | 5829 | 13.8 | 1493/1597 |
| pdf | Plain Markdown | 40/40 | 4753 | 12.8 | 1520/1597 |
| pdf | MarkItDown | 40/40 | 7846 | 131.9 | 1529/1597 |
| screen | VQMD | 40/40 | 7003 | 1086.1 | 1530/1562 |
| screen | Plain Markdown | 40/40 | 6019 | 875.6 | 1557/1562 |
| screen | MarkItDown | 0/40 | — | 56.0 | — |
| recording | VQMD | 8/8 | 4092 | 3571.8 | 21/21 |
| recording | Plain Markdown | 8/8 | 11088 | 10643.0 | 21/21 |
| recording | MarkItDown | 0/8 | — | 139.3 | — |
| recording | FFmpeg OCR | 0/8 | — | 826.0 | — |

## What ran

- **VQMD 0.2.0** used default visual processing with English Tesseract, no semantic model or speech, a 300-sample ceiling and a deliberately nonbinding token budget. The runner rejects warnings or omitted events. Counts include the header and all serialized events.
- **Plain Markdown** is an explicit baseline implemented here. It emits every sample with timestamp, palette, detected text and current tracks, using the same decoding and vision functions. For PDF it joins normalized page text from pypdf. Markdown itself does not mandate frame repetition. A human or another tool can also express changes in Markdown.
- **Microsoft MarkItDown 0.1.10** used its local default converters with plugins disabled. It returned empty text on the 56 still images and three MP4s and reported unsupported format for eight WebMs. Only the PDFs yielded a token comparison. No vision language model, Azure endpoint or third-party plugin was configured.
- **FFmpeg and Tesseract** used the first frame and scene changes above 0.20 at 960 pixels wide. This baseline only captures OCR. It returned no text on the browser recordings. Scene detection can miss changes on similar backgrounds and the first frame can be blank. Its text on other clips can include false positives.
- **Unavailable** were Azure Content Understanding and native multimodal API comparisons. No model inference cost, video billing tokens or answer accuracy was measured. Local compute still costs time and energy.

## What the 107 files represent

The corpus contains 19 existing sample files and 88 controlled captures. It is a reproducible workload, not a random sample of user uploads.

- **clip** includes bikes, carphone_pristine and Big Buck Bunny from scikit-video. Two are camera clips and one is animation.
- **photo** covers 16 bundled scikit-image inputs including photographs, textures and text images.
- **pdf** and **screen** use different Python standard library modules. Chromium printed 40 first-page PDFs and captured 40 screenshots of rendered pydoc content at 960 × 640.
- **recording** contains eight browser recordings, roughly 9–11 seconds each. Each visits three pages with 2.25-second dwell requests. They reuse eight modules in rotating order, so they are related observations. Media and source documents stay on the machine that prepares the corpus.

### How to interpret word hits

For each document or screenshot, the reference is the set of distinct visible ASCII alphabetic words of at least four letters in the browser viewport before capture. PDF pagination can shift text. The recording check uses only the module names, excluding the three-letter name csv. Repeated occurrences within a file count once. The totals sum per-file counts. VQMD checks text and OCR payloads separated by spaces, so a word split across chunks can lose a match. Baselines are searched as emitted.

A hit does not establish when the word appeared, whether the output contains false statements or whether a model can answer questions. There are no semantic labels for the sample images or MP4 clips. The results do not establish a general advantage over Markdown, MarkItDown or direct video understanding.

## Reproduce

From the checkout, use a fresh Python 3.12 environment with FFmpeg and English Tesseract on PATH.

```sh
python -m pip install ".[web,docs,compare]" -r benchmarks/requirements.txt
python -m playwright install chromium ffmpeg
python -m benchmarks.corpus .bench-data
OMP_THREAD_LIMIT=1 python -m benchmarks.run .bench-data .bench-data/new.csv
python -m benchmarks.report .bench-data/new.csv
```

To display the committed measurements without running OCR, use `python -m benchmarks.report vqmd/results.csv`. In the local playground expand **Benchmarks** to explore the same CSV by input. Use **Compare full outputs** with short trusted files to inspect the actual strings.

The published run used Python 3.12, Chromium 158.0.8127.0, FFmpeg 7.1.6, Tesseract 5.5.0 and cl100k_base. The recording measurements were collected in separate local passes for MarkItDown and the other methods. The vocabulary may download once. Fonts, source versions, rendering speed, codec builds, detector output and scheduling affect the numbers. To use an existing Chromium executable set the CHROMIUM environment variable.
