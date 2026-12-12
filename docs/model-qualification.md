# Cloud vs local model qualification (FIN-505)

Same frozen test-split claims, same prompt, same output constraint, temperature 0. The only variable is
the model.

---

## Result

| Model | Correct | Wall | Cost |
| :-- | --: | --: | --: |
| `qwen2.5:7b-instruct` (NUC, Ollama) | **9/12 (75%)** | 17.0 s | $0 |
| `gpt-6.1-terra` (cloud) | **9/12 (75%)** | 41.1 s | $0.0011 |
| deterministic verifier (reference) | 183/240 (76.2%) | — | $0 |

**The local 7b matches the cloud model on this sample and is 2.4× faster**, because the request never
leaves the host.

## The sample is small, and that is stated rather than smoothed

Twelve claims from the **test** split. 9/12 vs 9/12 is **one claim from a tie and one claim from a
reversal**; the 95% interval on a 12-case proportion spans roughly ±25 points. This is a **qualification
signal, not a ranking**.

What it does establish: the local model is in the same band as the cloud model on the frozen task, it is
usable, and it costs nothing per call.

## What it does not establish

| Not established | Why it matters |
| :-- | :-- |
| Rank between the models | 12 cases cannot separate two models that agree on 9 |
| Behaviour on 240 claims | the full-set run has not been done |
| Extraction, citation correctness | only the verdict was scored |
| Concurrent load | measured one call at a time |
| The 32b `qwen2.5` | measured on a single task earlier at 2.3 tok/s; not run here |

## Reproducing it

```bash
# local, on the NUC through the tunnel
scp -P 2223 /tmp/fin505-cases.json root@127.0.0.1:/tmp/
ssh -p 2223 root@127.0.0.1 'python3 - <<PY ... ollama /api/generate ... PY'

# cloud
python - <<PY  # build_llm_client(provider=settings.resolved_critic_provider), tier=critic
PY
```

The claims are the `test` split of the frozen dataset (`data/golden/FROZEN.json`), so the sample is a
function of the frozen corpus rather than of what happened to be available.

## The honest summary

**The smallest local model qualifies for the profile on the evidence available**, and the evidence is
twelve claims. Saying more than that would be reporting a ranking the sample cannot support.
