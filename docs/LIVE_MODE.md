# Live Mode

Live mode is the credentialed workflow for running the pipeline against real brand inputs and current ad data.

## Required environment variables

Copy `env.example` to `.env` and fill in:

- `SEARCHAPI_API_KEY`
- `AZURE_OPENAI_ENDPOINT`
- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_DEPLOYMENT_TAGGER`
- `AZURE_OPENAI_DEPLOYMENT_SUMMARIZER`

## Recommended local setup

```bash
conda activate lumiad-adintel
uv pip install -e ".[dev]"
cp env.example .env
```

## Notes

- The public demo path is the best way to understand the project quickly.
- Live mode is intended for operators who want to run the full pipeline on real inputs.
- Keep generated raw/tagged/intermediate outputs local unless they are explicitly sanitized for sharing.
