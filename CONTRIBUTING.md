# Contributing

Create a branch from main and use Python 3.11 or 3.12. Install Tesseract for the OCR benchmark.

```sh
python -m pip install -e ".[web,docs,test]"
ruff format vqmd examples tests
ruff check vqmd examples tests
python -m unittest discover -v
python -m examples.benchmark
```

Include a minimal test for each behavior change. For compression changes, include the input recipe, tokenizer, before and after counts, retained facts and runtime. Keep fixtures synthetic or include clear rights to redistribute. Avoid posting personal recordings or access credentials.

## Useful first contributions

- Add multilingual OCR fixtures and document the required language packs.
- Test short error banners that appear between two sampled frames.
- Improve table extraction while retaining row and column context.
- Compare detection against hand-labeled examples with overlapping regions.

Discuss changes to the file grammar before implementation. Contributions use the repository's Apache 2.0 license.
