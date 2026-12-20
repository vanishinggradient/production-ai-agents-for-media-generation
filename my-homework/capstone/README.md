# Capstone skeleton

Two mediafactory apps, one per proposal. Fake mode only. No paid calls.

- `apps/festival_greetings/`: 100 synthetic Japan Habba people. Card, speech and a 10-record video sample.
- `apps/product_ad_shots/`: 100 synthetic D2C SKUs. Keyframe, voice-over and a 10-record video sample.

Both run `plan`, `image` with judge, `speech` after image PASS, and `video` for the stage sample.

## Fake run

From `repo/`:

```bash
uv run mediafactory doctor --app my-homework/capstone/apps/festival_greetings
uv run mediafactory batch --app my-homework/capstone/apps/festival_greetings --records my-homework/capstone/apps/festival_greetings/records-sample3.csv --fake --jobs 1 --run-id festival-fake-3 --root my-homework/capstone

uv run mediafactory doctor --app my-homework/capstone/apps/product_ad_shots
uv run mediafactory batch --app my-homework/capstone/apps/product_ad_shots --records my-homework/capstone/apps/product_ad_shots/records-sample3.csv --fake --jobs 1 --run-id product-ad-fake-3 --root my-homework/capstone
```

Output goes to `my-homework/capstone/runs/<run-id>/`. Check `summary.json`, `events.jsonl` and `items/<id>/`.
`records-sample3.csv` is the first 3 rows. `records.csv` has 100 rows for the full batch.

## Live run

- Set `TOKEN_FACTORY_API_KEY`, the endpoint URLs and tokens, and the bucket in `.env`. Do not commit it.
- Use `records.csv` and drop `--records`.
- Replace `--fake` with `--confirm-create`.
- `models.yaml` sets the models, revisions and GPUs. Product ad uses the H100 14B video. Festival uses the L40S 5B profile.
- Budget caps are in each `application.yaml`. The proposal estimates are `$2.09` and `$3.64`.
- The festival Japanese line is off. The repo pins English (`lang_code="a"`, voice `af_heart`).
- A live run spends money. Try one record first.

No bucket writes, no GPU Jobs, no Token Factory calls. No commit.
