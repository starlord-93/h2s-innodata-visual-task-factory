# Cost estimate: model evaluation on Amazon Bedrock

## Summary

One full evaluation of one model costs less than USD 3 for most Bedrock vision models. The most expensive model in the table costs about USD 9 for the full run with sweeps. Generation, validation and reports run locally and cost nothing.

## Prices

Source: AWS Price List API (offers `AmazonBedrock`, `AmazonBedrockService`, `AmazonBedrockFoundationModels`), region `us-east-1`, on-demand standard tier, in-region inference. Publication dates 3 to 5 Dec 2026, read on 5 Dec 2026. Prices are USD per 1 million tokens. Global cross-region inference is about 10% lower for the models that offer it. Other regions can cost more.

## Assumptions

| Item | Value | Basis |
|---|---|---|
| Image size | 640 x 480 PNG | Fixed by the renderer |
| Prompt text | about 100 tokens | System prompt plus question: 280 to 425 characters |
| Image tokens | 1,700 (high estimate) | Tile-based encoders vary. This value is set high on purpose. |
| Input tokens per call | 1,800 | Image plus text, rounded up |
| Output tokens per call | 200 typical, 600 maximum | The prompt asks for brief reasoning. `maxTokens` is 600. |
| Main run | 330 calls | 11 families x 30 tasks |
| Sweeps | 400 calls | 3 sweeps x 6 or 7 values x 20 tasks |

## Cost per model (USD)

| Model | Input / 1M | Output / 1M | Main run, typical | Main run, maximum | Main run + sweeps, maximum |
|---|---:|---:|---:|---:|---:|
| Amazon Nova Lite | 0.06 | 0.24 | 0.05 | 0.08 | 0.18 |
| Amazon Nova Pro | 0.80 | 3.20 | 0.69 | 1.11 | 2.45 |
| Amazon Nova 2 Lite | 0.33 | 2.75 | 0.38 | 0.74 | 1.64 |
| Amazon Nova 2 Pro | 1.375 | 11.00 | 1.54 | 2.99 | 6.62 |
| Amazon Nova Premier | 2.50 | 12.50 | 2.31 | 3.96 | 8.76 |
| Meta Llama 3.2 11B Vision | 0.16 | 0.16 | 0.11 | 0.13 | 0.28 |
| Meta Llama 3.2 90B Vision | 0.72 | 0.72 | 0.48 | 0.57 | 1.26 |
| Meta Llama 4 Scout 17B | 0.17 | 0.66 | 0.14 | 0.23 | 0.51 |
| Meta Llama 4 Maverick 17B | 0.24 | 0.97 | 0.21 | 0.33 | 0.74 |
| Google Gemma 3 27B | 0.23 | 0.38 | 0.16 | 0.21 | 0.47 |
| Qwen3 VL 235B A22B | 0.53 | 2.66 | 0.49 | 0.84 | 1.86 |
| Mistral Pixtral Large 25.02 | 2.00 | 6.00 | 1.58 | 2.38 | 5.26 |

Formula: calls x (input tokens x input price + output tokens x output price) / 1,000,000.

## Suggested model set

Five models from three providers give a clear comparison from small to large:

| Model | Main run + sweeps, maximum |
|---|---:|
| Nova Lite | 0.18 |
| Nova Pro | 2.45 |
| Llama 3.2 90B Vision | 1.26 |
| Llama 4 Maverick 17B | 0.74 |
| Qwen3 VL 235B A22B | 1.86 |
| **Total** | **6.49** |

All 12 models in the first table cost about USD 30 at the maximum.

## Other AWS cost

| Item | Cost |
|---|---|
| Run from a laptop | None. Generation, validation and reports run locally. |
| Data transfer | Negligible. Images are 2 to 58 KB, 16 KB on average. 730 calls send about 12 MB. |
| EC2, if used | Instance hours only. A small instance for one hour costs cents. |
| S3, CloudWatch | Not used by the tool. |

## Control the cost

1. Run a small test first: `--limit 20`.
2. Watch the real token counts. Each response line in `responses/<model>.jsonl` stores `usage.input_tokens` and `usage.output_tokens`.
3. A rerun sends only the tasks that have no saved response. No call is paid twice.
4. Set an AWS Budgets alert before a large run.

Prices change. Check the Bedrock pricing page for your region before a large run.
