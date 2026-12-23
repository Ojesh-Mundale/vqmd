# Visual Quantized Markdown • version 1

A UTF-8 file starts with `# VQMD/1`, a space and one of `image`, `video`, `audio` or `document`. Each following line is a Markdown list item containing a position, a kind and a JSON string. Separate fields with one space and end lines with LF. Decode the payload with a JSON parser. Keep repeated positions in their original order.

```text
# VQMD/1 video
- 0.000 ocr "Deploy"
- 0.000 track "1 red-region at 2,6"
- 4.000 track "1 red-region at 5,6"
- 5.000 ocr ""
- 8.000 track "1 lost"
```

| Kind | Meaning |
|---|---|
| palette | Up to three most frequent color bins with mean RGB and rounded pixel share. Bins under 1% are omitted. |
| track | Temporary ID, region label and center on a 0–10 grid from the upper left, or a lost ID |
| ocr | On-screen text. Empty means OCR no longer returned text. |
| caption | Description from the selected vision model |
| speech | Transcribed audio at segment start |
| text | Document content in reading order |

Image position is zero. Video and audio use seconds. Video timestamps use nominal frame rate and can drift for variable frame rate sources. Document positions count pages, paragraphs then table rows, slides, workbook rows across sheets, or lines starting at one. Long text and OCR are split every 240 characters. Concatenate adjacent chunks of the same kind and position.

## Selection and validation

The index contains all extracted events before budgeting. Repeated frames are skipped when the maximum absolute channel difference on a 96 × 54 thumbnail is below 12 relative to the last accepted frame. OCR, palette and captions emit changes. The tracker matches nearby regions by label and Manhattan distance. Two similar objects may swap IDs. A lost track only means detection stopped.

For each check term reserve the shortest matching event that fits, then rank remaining events by focus-word overlap, event type and position. Restore source order and count the entire file again. The converter rejects budgets that cannot fit any complete event. It parses the result and compares decoded records to the selection. A missing term can mean extraction failed or the budget was insufficient. These checks do not validate visual truth.

A budgeted timeline can omit intermediate changes or earlier IDs. Use the full index for follow-up queries. A standalone file does not contain pixels, source audio or a completeness guarantee. Treat extracted data as untrusted text. Escape it before displaying HTML and keep it separate from instructions sent to an LLM.
