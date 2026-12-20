# Model licences

May we use each model for this purpose? One row per model the factory calls. Read each model card
on the day you fill this in and record the date; licences change. Add a row for every model your
capstone adds, and say "not confirmed" where you could not read the licence.

**Purpose of use.** The status column only means something against a stated purpose. For this
course, the purpose is **research and education, not commercial use** (course decision,
2026-11-19). If your capstone will be used commercially, state that purpose instead and re-rate
every row: at least one model below would turn red.

**Models in your Module 3 run.** Sana's card was read on the Hugging Face `main` branch on
**2026-11-19**. Gemma's card is gated, so its licence was read from the Gemma Terms of Use on
**2026-12-08** (terms last modified 2026-04-01).

| Role | Model | Licence (card tag) | Use note | Status | Source |
|---|---|---|---|---|---|
| Image (Module 3 worker) | `Efficient-Large-Model/Sana_1600M_1024px_diffusers` | apache-2.0 (the card also shows an MIT badge) | **The card says "intended for research purposes only."** Factual depictions of people or events are out of scope. The text encoder (Gemma-2-2B-IT) falls under the Gemma Terms of Use. Licence file not confirmed (404). Fits this course's research-and-education purpose; **would be red for commercial use**, which would need a different image model. | green for course use | [card](https://huggingface.co/Efficient-Large-Model/Sana_1600M_1024px_diffusers) |
| Judge (vision LLM, Module 3) | `google/gemma-3-27b-it` | gemma (Gemma Terms of Use) | No field-of-use limit stated: research, education and commercial use are not singled out. Use must follow the Gemma Prohibited Use Policy and applicable law. Google claims no rights in the outputs. Redistributing the model carries notice duties; calling it on Token Factory does not redistribute it. | green | [terms](https://gemma.ai/resources/terms/), [prohibited use](https://gemma.ai/resources/prohibited-use/) |

**Other course models**, from `examples/mediafactory/config/models.yaml` in the course repo (the
factory's speech, video and music steps), read on **2026-11-19**.

| Role | Model | Licence (card tag) | Use note | Status | Source |
|---|---|---|---|---|---|
| Planner (LLM) | `openai/gpt-oss-120b` | apache-2.0 | No use restriction stated. The card names a technical requirement only: use the harmony response format. | green | [card](https://huggingface.co/openai/gpt-oss-120b) |
| Judge (vision LLM) | `moonshotai/Kimi-K3` | kimi-k3 (custom) | Commercial use allowed. Above $20M revenue in 12 months, Model-as-a-Service use needs a separate agreement. Above 100M monthly users or $20M monthly revenue, "Kimi K3" must be shown in the UI. None of this applies to non-commercial course use. | green | [card](https://huggingface.co/moonshotai/Kimi-K3), [licence](https://huggingface.co/moonshotai/Kimi-K3/blob/main/LICENSE) |
| Speech | `hexgrad/Kokoro-82M` | apache-2.0 | No use restriction stated; the card welcomes real deployments. | green | [card](https://huggingface.co/hexgrad/Kokoro-82M) |
| Video | `Wan-AI/Wan2.2-I2V-A14B-Diffusers` | apache-2.0 | Conduct terms only: shared content must not violate applicable laws. The card claims no rights over generated content. Licence file not confirmed (404). | green, file not confirmed | [card](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B-Diffusers) |
| Video (alternative) | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` | apache-2.0 | Same terms as the A14B model. Licence file not confirmed (404). | green, file not confirmed | [card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers) |
| Music | `ACE-Step/acestep-v15-xl-turbo-diffusers` | mit | No use restriction stated. The text encoder (Qwen3-Embedding-0.6B) is Apache-2.0. | green | [card](https://huggingface.co/ACE-Step/acestep-v15-xl-turbo-diffusers) |

None of these cards says anything about marking or watermarking generated content, so
readiness row 5 (AI-content marking) has to be covered by your own pipeline.

**Your models**

| Role | Model | Licence (card tag) | Use note | Status | Source | Date checked |
|---|---|---|---|---|---|---|
| | | | | | | |
