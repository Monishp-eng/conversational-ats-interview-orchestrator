# Fine-Tuning Plan: Qwen 3.5 9B × 16-bit LoRA × RTX 4090

## Locked Decisions

| Parameter | Your Choice |
|-----------|-------------|
| **Model** | `Qwen/Qwen3.5-9B` (hybrid Gated Delta Networks + softmax attention, 32 layers, 4096 hidden dim, 256K native context) |
| **Method** | 16-bit LoRA (full FP16 base weights + LoRA adapters — NOT QLoRA) |
| **Precision** | FP16 |
| **Framework** | Unsloth |
| **Hardware** | NVIDIA RTX 4090 — 24 GB VRAM |
| **License** | Apache 2.0 ✅ |

---

## 1. VRAM Budget: You Are at the Razor's Edge

16-bit LoRA on a 9B model loads the **full FP16 base weights** into VRAM. This is the single most important constraint in your entire training plan.

### 1.1 Memory Breakdown

| Component | VRAM Estimate |
|-----------|--------------|
| Base model weights (9B × 2 bytes FP16) | **~17.2 GB** |
| LoRA adapter weights (rank 32, all linear, FP16) | **~0.15 GB** |
| AdamW optimizer states (2 states × LoRA params, 8-bit) | **~0.15 GB** |
| Gradients (LoRA params only) | **~0.08 GB** |
| Activations + KV cache (seq_len=2048, batch=1, gradient checkpointing ON) | **~3.5-4.5 GB** |
| CUDA kernels + fragmentation overhead | **~0.5-1.0 GB** |
| **Total estimated** | **~21.5-23.0 GB** |
| **Available** | **24.0 GB** |
| **Headroom** | **1.0-2.5 GB** ⚠️ |

> [!WARNING]
> **You have 1-2.5 GB of headroom.** This means:
> - Batch size **MUST** be 1. Batch size 2 will OOM.
> - `max_seq_length` above 2048 risks OOM on longer samples.
> - Gradient checkpointing is **mandatory** — without it, activations alone would consume ~12+ GB.
> - Close ALL other GPU processes (browsers, desktop compositors, etc.) before training.
> - Monitor with `watch -n 1 nvidia-smi` during the first 50 steps.

### 1.2 OOM Recovery Plan

If you hit OOM despite the above:

| Action | VRAM Saved | Quality Impact |
|--------|-----------|---------------|
| Reduce `max_seq_length` from 2048 → 1536 | ~0.8 GB | Minimal — most interview Q&A fits in 1K tokens |
| Reduce LoRA rank from 32 → 16 | ~0.08 GB | Small — rank 16 is sufficient for classification/scoring |
| Switch to `adamw_8bit` → `sgd` | ~0.1 GB | Moderate — SGD converges slower, needs lower LR |
| **Nuclear option**: Switch to QLoRA (4-bit base) | ~12 GB saved | Minor quality loss — Unsloth 4-bit is highly optimized |

---

## 2. Qwen 3.5 Thinking Mode Strategy

Qwen 3.5 has a **hybrid reasoning architecture** with toggleable thinking mode (`<think>` tags). This is critical for your fine-tuning:

### 2.1 Recommendation Per Task

| Task | Thinking Mode | Rationale |
|------|--------------|-----------|
| **Technical Evaluation** (scoring 0-100) | ✅ Enable | Multi-criteria grading (correctness/depth/reasoning) benefits from chain-of-thought before producing scores |
| **Vagueness Classification** (binary) | ❌ Disable | Simple binary classification doesn't need reasoning overhead; non-thinking is faster and cheaper |
| **Question Generation** | ❌ Disable | Creative generation should be direct, not preceded by meta-reasoning |
| **Resume Screening** (ATS scoring) | ✅ Enable | Complex multi-field extraction + scoring benefits from structured reasoning |
| **Profile Extraction** (JSON) | ❌ Disable | Structured extraction is pattern-matching, not reasoning |
| **Interview Planning** | ❌ Disable | Plan generation is templated, not deductive |
| **Soft-Skills Evaluation** | ✅ Enable | Nuanced fluency/grammar/tone assessment benefits from explicit reasoning |

### 2.2 Training Data Format

For tasks where thinking is enabled, your training data must include `<think>` traces:

```json
{
  "messages": [
    {"role": "system", "content": "You are an expert technical evaluator..."},
    {"role": "user", "content": "Question: How does dependency injection work in FastAPI?\nCandidate Answer: FastAPI uses Depends() to inject..."},
    {"role": "assistant", "content": "<think>\nThe candidate mentions Depends() which is correct. They explain the basic mechanism but miss dependency overriding and sub-dependencies. Correctness is high (~80) but depth is moderate (~60) since no mention of yield dependencies or async. Reasoning is decent (~70).\n</think>\n{\"technical_score\": 70.0, \"criteria\": {\"correctness\": 80.0, \"depth\": 60.0, \"reasoning\": 70.0}, \"feedback\": \"Good understanding of basic DI with Depends(), but missing advanced patterns like yield dependencies, sub-dependencies, and dependency_overrides for testing.\", \"key_skills_verified\": [\"FastAPI\", \"Dependency Injection\"]}"}
  ]
}
```

For tasks where thinking is disabled, use standard format (no `<think>` tags):

```json
{
  "messages": [
    {"role": "system", "content": "You are a vagueness classifier..."},
    {"role": "user", "content": "Question: How did you handle database indexing?\nCandidate Answer: I have some experience with databases."},
    {"role": "assistant", "content": "{\"classification\": \"vague\", \"reason\": \"No specific mention of indexing types, tools, or concrete implementation details.\"}"}
  ]
}
```

### 2.3 Controlling Thinking at Inference

After deploying your fine-tuned model via Ollama, control thinking per-request:

```python
# In your agent code — enable thinking for technical eval
ollama_payload = {
    "model": "interview-qwen3.5-9b",
    "messages": [...],
    "stream": False,
    "format": "json",
    "options": {"enable_thinking": True}   # for eval tasks
}

# Disable thinking for classification (faster)
ollama_payload = {
    "model": "interview-qwen3.5-9b",
    "messages": [...],
    "stream": False,
    "format": "json",
    "options": {"enable_thinking": False}  # for guardrail tasks
}
```

---

## 3. Exact Training Configuration

### 3.1 Complete Unsloth Training Script

```python
# train_interview_model.py
# Qwen 3.5 9B — 16-bit LoRA — FP16 — RTX 4090 (24 GB)

import torch
from unsloth import FastLanguageModel
from trl import SFTTrainer
from transformers import TrainingArguments
from datasets import load_dataset

# ============================================================
# 1. Load Model — Full FP16 (NOT 4-bit)
# ============================================================
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="Qwen/Qwen3.5-9B",
    max_seq_length=1536,
    dtype=torch.float16,       # FP16 — your choice
    load_in_4bit=False,        # Full 16-bit — NOT QLoRA
)

# ============================================================
# 2. Configure LoRA Adapters
# ============================================================
model = FastLanguageModel.get_peft_model(
    model,
    r=32,                      # Rank 32 — good capacity for multi-task
    target_modules=[
        "q_proj", "k_proj", "v_proj", "o_proj",
        "gate_proj", "up_proj", "down_proj",
    ],
    lora_alpha=32,             # alpha == rank (1:1 scaling, Unsloth default)
    lora_dropout=0,            # Unsloth recommends 0 for optimized kernels
    bias="none",
    use_gradient_checkpointing="unsloth",  # CRITICAL — saves ~8 GB VRAM
    random_state=42,
)

# Print trainable parameters
model.print_trainable_parameters()
# Expected: ~0.4-0.5% of 9B = ~36-45M trainable params

# ============================================================
# 3. Load Dataset
# ============================================================
dataset = load_dataset("json", data_files={
    "train": "data/interview_train.jsonl",
    "validation": "data/interview_val.jsonl",
})

# Format: each row has a "messages" field (list of dicts with role/content)
# Unsloth auto-detects ChatML / Qwen chat template from tokenizer

# ============================================================
# 4. Training Arguments — Tuned for RTX 4090 + 16-bit LoRA
# ============================================================
training_args = TrainingArguments(
    output_dir="./checkpoints/qwen3.5-9b-interview-lora",
    
    # Batch sizing — TIGHT VRAM budget
    per_device_train_batch_size=1,       # MUST be 1 for 16-bit 9B
    gradient_accumulation_steps=16,      # Effective batch = 16
    
    # Learning rate — lower than QLoRA because FP16 base is more sensitive
    learning_rate=2e-5,
    lr_scheduler_type="cosine",
    warmup_ratio=0.05,                   # 5% warmup steps
    
    # Epochs
    num_train_epochs=3,
    
    # Precision
    fp16=True,
    bf16=False,                          # RTX 4090 supports both; FP16 per your choice
    
    # Optimizer
    optim="adamw_8bit",                  # 8-bit Adam saves ~0.15 GB vs full AdamW
    weight_decay=0.01,
    max_grad_norm=1.0,
    
    # Logging
    logging_steps=5,
    logging_dir="./logs",
    report_to="none",                    # or "wandb" if you want tracking
    
    # Checkpointing
    save_strategy="steps",
    save_steps=200,
    save_total_limit=3,                  # Keep only last 3 checkpoints (disk space)
    
    # Evaluation
    eval_strategy="steps",
    eval_steps=200,
    load_best_model_at_end=True,
    metric_for_best_model="eval_loss",
    greater_is_better=False,
    
    # Misc
    seed=42,
    dataloader_num_workers=2,
    remove_unused_columns=False,
)

# ============================================================
# 5. Train
# ============================================================
trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    train_dataset=dataset["train"],
    eval_dataset=dataset["validation"],
    args=training_args,
    max_seq_length=1536,
    packing=True,                        # Sequence packing for efficiency
)

print("Starting training...")
print(f"GPU: {torch.cuda.get_device_name(0)}")
print(f"VRAM: {torch.cuda.get_device_properties(0).total_mem / 1e9:.1f} GB")

trainer.train()

# ============================================================
# 6. Save LoRA Adapters
# ============================================================
model.save_pretrained("./final_model/lora_adapters")
tokenizer.save_pretrained("./final_model/lora_adapters")
print("LoRA adapters saved.")

# ============================================================
# 7. Export Merged GGUF for Ollama Deployment
# ============================================================
# Q4_K_M: Best quality-to-size ratio for Ollama inference
model.save_pretrained_gguf(
    "./final_model/gguf",
    tokenizer,
    quantization_method="q4_k_m",        # 4-bit for inference (saves VRAM at serve time)
)
print("GGUF export complete.")

# Also export FP16 GGUF if you want max quality inference (needs ~18 GB VRAM)
# model.save_pretrained_gguf("./final_model/gguf_f16", tokenizer, quantization_method="f16")
```

### 3.2 Hyperparameter Justification

| Parameter | Value | Why |
|-----------|-------|-----|
| **LoRA rank** | 32 | Your model serves 7 distinct tasks (question gen, tech eval, vagueness, resume, profile, planning, soft-skills). Rank 32 gives enough capacity for multi-task without overfitting. Rank 16 would underfit; rank 64 would waste VRAM. |
| **LoRA alpha** | 32 | 1:1 ratio with rank is the Unsloth recommendation. Effective learning rate scaling = alpha/rank = 1.0. |
| **Dropout** | 0 | Unsloth's custom Triton kernels are optimized for dropout=0. Using dropout>0 disables some optimizations and costs ~0.3 GB extra. |
| **LR: 2e-5** | 2e-5 | 16-bit LoRA (FP16 base) is more sensitive than QLoRA (4-bit base). Start 10× lower than the typical QLoRA rate of 2e-4. If the model undertrains, increase to 5e-5. |
| **Batch 1 × accum 16** | Effective=16 | Batch 1 is forced by VRAM. 16 accumulation steps give a reasonable effective batch size. |
| **Warmup 5%** | 5% | Slightly higher warmup than QLoRA to stabilize the FP16 base model gradients. |
| **3 epochs** | 3 | Standard for instruction tuning. 1 epoch undertrains; 5 epochs memorizes on <10K samples. |
| **max_seq_length 1536** | 1536 | Reduced from 2048 as part of OOM Recovery. Qwen 3.5 supports 256K, but each token costs VRAM. Interview Q&A pairs rarely exceed 1024 tokens. 1536 provides comfortable headroom (~0.8 GB saved) without impacting quality. |
| **Packing: True** | Yes | Short samples (interview Q&A ~200-500 tokens) waste compute without packing. Packing concatenates samples to fill the 1536 context window, giving ~3-4× throughput improvement. |

---

## 4. Dataset Creation Pipeline

### 4.1 You Need to Build a Dataset from Scratch

Your codebase has **zero training data**. Here is the concrete pipeline:

### 4.2 Phase 1: Synthetic Generation (Week 1)

Use a frontier model (GPT-4o, Claude, Gemini 1.5 Pro) as a **teacher** to generate high-quality training examples for each task:

```python
# generate_training_data.py
# Uses a frontier model API to create labeled examples

import json
import openai  # or anthropic, google.generativeai

client = openai.OpenAI()  # Configure your API key

TASKS = {
    "technical_eval": {
        "system": "Generate a realistic technical interview evaluation example...",
        "count": 2000,
        "schema": {"question": str, "answer": str, "scores": dict, "feedback": str}
    },
    "vagueness_classification": {
        "system": "Generate a realistic interview answer vagueness classification...",
        "count": 1000,
        "schema": {"question": str, "answer": str, "classification": str, "reason": str}
    },
    "question_generation": {
        "system": "Generate a realistic interview question generation example...",
        "count": 1500,
        "schema": {"skill": str, "difficulty": int, "project": dict, "question": str}
    },
    "resume_screening": {
        "system": "Generate a realistic ATS resume screening example...",
        "count": 800,
        "schema": {"resume_text": str, "jd": str, "analysis": dict}
    },
    "soft_skills_eval": {
        "system": "Generate a realistic interview soft-skills evaluation...",
        "count": 1000,
        "schema": {"transcript": str, "score": float, "feedback": str}
    }
}
# Total: ~6,300 samples
```

### 4.3 Phase 2: Expert Validation (Week 2)

- Sample 10% (~630 examples) randomly
- Have 2-3 HR domain experts validate scoring accuracy
- Target: >80% inter-annotator agreement
- Discard examples where experts disagree by >15 points on scoring

### 4.4 Phase 3: Formatting (Week 2)

Convert all examples to the Qwen 3.5 ChatML format:

```jsonl
{"messages": [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}, {"role": "assistant", "content": "<think>reasoning trace</think>\n{\"scores\": ...}"}]}
{"messages": [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}, {"role": "assistant", "content": "{\"classification\": \"vague\", ...}"}]}
```

Split: **90% train / 5% validation / 5% test** (held-out)

### 4.5 Dataset Size Estimates

| Task | Training Samples | Validation | Test |
|------|-----------------|------------|------|
| Technical Evaluation | 1,800 | 100 | 100 |
| Vagueness Classification | 900 | 50 | 50 |
| Question Generation | 1,350 | 75 | 75 |
| Resume Screening | 720 | 40 | 40 |
| Soft-Skills Evaluation | 900 | 50 | 50 |
| Profile Extraction | 180 | 10 | 10 |
| Interview Planning | 180 | 10 | 10 |
| **Total** | **6,030** | **335** | **335** |

---

## 5. Training Time Estimate

| Metric | Estimate |
|--------|----------|
| Total training samples | ~6,000 |
| Effective batch size | 16 |
| Steps per epoch | ~375 |
| Total steps (3 epochs) | ~1,125 |
| Time per step (Unsloth, RTX 4090, seq=2048, batch=1) | ~3-4 seconds |
| **Total training time** | **~55-75 minutes** |
| First-run kernel compilation overhead | +5-10 minutes |
| **Total wall clock** | **~65-85 minutes** |

> [!TIP]
> This is remarkably fast. Unsloth's custom Triton kernels for Qwen 3.5 make the RTX 4090 extremely efficient for 9B models. You can iterate on hyperparameters with rapid turnaround.

---

## 6. Deployment: Ollama Drop-In Replacement

### 6.1 Export and Register

After training completes, the script exports GGUF. Then register with Ollama:

```bash
# 1. Create Modelfile
cat > Modelfile << 'MODELFILE'
FROM ./final_model/gguf/unsloth.Q4_K_M.gguf

# Qwen 3.5 chat template (auto-detected from tokenizer, but explicit is safer)
TEMPLATE """<|im_start|>system
{{ .System }}<|im_end|>
<|im_start|>user
{{ .Prompt }}<|im_end|>
<|im_start|>assistant
{{ .Response }}<|im_end|>
"""

# Inference parameters
PARAMETER temperature 0.3
PARAMETER top_p 0.9
PARAMETER stop "<|im_end|>"
PARAMETER num_ctx 4096
MODELFILE

# 2. Register with Ollama
ollama create interview-qwen3.5-9b -f Modelfile

# 3. Test
ollama run interview-qwen3.5-9b "Grade this answer: What is dependency injection in FastAPI?"

# 4. Verify JSON output
curl http://localhost:11434/api/chat -d '{
  "model": "interview-qwen3.5-9b",
  "messages": [{"role": "user", "content": "Test"}],
  "format": "json",
  "stream": false
}'
```

### 6.2 Codebase Changes (Minimal)

Only **two config values** need to change across the entire project:

```diff
# backend/shared/config.py
- MODEL_NAME: str = Field(default="llama3.2:latest")
+ MODEL_NAME: str = Field(default="interview-qwen3.5-9b")

# backend/agents/conversational_ai/config.py
- MODEL_NAME: str = Field(default="gemma3:4b")
+ MODEL_NAME: str = Field(default="interview-qwen3.5-9b")
```

Everything else (API endpoints, JSON parsing, prompt templates) stays identical because Ollama's `/api/chat` and `/api/generate` interfaces are model-agnostic.

### 6.3 Inference VRAM on RTX 4090

| GGUF Quantization | VRAM at Inference | Tokens/sec | Recommendation |
|-------------------|-------------------|------------|----------------|
| Q4_K_M | ~5.5 GB | 80-110 t/s | ✅ **Best for production** — leaves 18+ GB free for Whisper, other processes |
| Q5_K_M | ~6.5 GB | 70-95 t/s | Good quality/size tradeoff |
| Q8_0 | ~9.5 GB | 50-70 t/s | Higher quality, still comfortable |
| F16 | ~18.5 GB | 35-45 t/s | Maximum quality, tight alongside Whisper |

> [!TIP]
> **Use Q4_K_M for production.** The quality difference vs F16 is negligible for JSON-structured outputs, and you free up VRAM for Whisper (large-v3 needs ~3-4 GB) to co-exist on the same GPU.

---

## 7. Risks Specific to Your Setup

### 7.1 Updated Risk Matrix

| Risk | Severity | Likelihood | Your Mitigation |
|------|----------|-----------|-----------------|
| **OOM during training** | 🔴 High | High | Batch=1 + gradient checkpointing + monitor nvidia-smi. Fallback: drop to QLoRA. |
| **Reasoning oscillation** (Qwen 3.5 infinite thinking loop) | 🟡 Medium | Medium | Set `presence_penalty=1.5` in Ollama; disable thinking for simple tasks; add `max_tokens` limit. |
| **JSON output breaks post-fine-tune** | 🔴 High | Medium | Include 20%+ pure JSON formatting examples in training data; always use `format: "json"` in Ollama. |
| **Chat template mismatch after GGUF export** | 🔴 High | Medium | Explicitly set the Qwen 3.5 ChatML template in Modelfile; test with `ollama run` before deploying. |
| **Catastrophic forgetting of base capabilities** | 🟡 Medium | Low | LoRA only modifies 0.5% of params; rank 32 is conservative. Train ≤3 epochs. |
| **Synthetic data bias** | 🟡 Medium | High | Validate with human experts; diversify frontier model prompts; include edge cases (wrong answers, partial answers, nonsense). |
| **Kernel compilation failures** (Unsloth + Qwen 3.5) | 🟢 Low | Low | Use `pip install --upgrade --force-reinstall --no-cache-dir unsloth unsloth_zoo` and `transformers>=5.0`. |
| **Training instability (FP16 + low batch)** | 🟡 Medium | Medium | Use gradient clipping (`max_grad_norm=1.0`); if loss spikes, reduce LR to 1e-5. |

### 7.2 16-bit LoRA vs QLoRA: Your Tradeoff

You explicitly chose 16-bit LoRA over QLoRA. Here's what you gain and lose:

| Dimension | 16-bit LoRA (Your Choice) | QLoRA (Alternative) |
|-----------|--------------------------|---------------------|
| Base model precision | FP16 (full) | NF4 (4-bit quantized) |
| Training VRAM | ~22 GB ⚠️ | ~6.5 GB ✅ |
| Quality ceiling | Higher — no quantization noise | Slightly lower — NF4 introduces ~0.5-1% quality loss |
| Batch size | 1 (forced) | 4-8 (plenty of headroom) |
| Gradient stability | Better — full precision gradients | Slightly noisier — dequantization errors propagate |
| Iteration speed | Same steps/sec with Unsloth | Same (Unsloth optimizes both paths) |
| **Verdict** | **Worth it IF you can tolerate batch=1 and OOM risk** | **Safer, nearly equivalent quality** |

> [!IMPORTANT]
> Your choice of 16-bit LoRA is defensible. The quality advantage over QLoRA is real but small (~1-3% on benchmarks). The main risk is OOM instability. If you hit persistent OOM issues, switching to QLoRA is not a failure — it's a pragmatic optimization.

---

## 8. Evaluation Plan (Before & After Fine-Tuning)

### 8.1 Baseline Measurement (MUST do before training)

Run the current Gemma 3 4B (or base Qwen 3.5 9B before fine-tuning) on the held-out 335-sample test set:

```python
# evaluate_model.py
import json, requests
from sklearn.metrics import f1_score, mean_absolute_error
from scipy.stats import spearmanr

def evaluate_technical_scoring(test_samples, model_name):
    """Measure MAE and rank correlation for technical evaluation."""
    predicted_scores, true_scores = [], []
    
    for sample in test_samples:
        response = requests.post("http://localhost:11434/api/chat", json={
            "model": model_name,
            "messages": sample["messages"][:2],  # system + user only
            "format": "json", "stream": False
        })
        pred = json.loads(response.json()["message"]["content"])
        true = json.loads(sample["messages"][2]["content"])  # ground truth
        
        predicted_scores.append(pred.get("technical_score", 0))
        true_scores.append(true.get("technical_score", 0))
    
    mae = mean_absolute_error(true_scores, predicted_scores)
    rho, _ = spearmanr(true_scores, predicted_scores)
    return {"MAE": mae, "Spearman_rho": rho}
```

### 8.2 Success Criteria

| Metric | Baseline Target (pre-FT) | Post-FT Target |
|--------|--------------------------|----------------|
| Technical scoring MAE | Measure (likely 15-25) | < 10 |
| Technical scoring Spearman ρ | Measure (likely 0.5-0.7) | > 0.85 |
| Vagueness classification F1 | Measure (likely 0.70-0.80) | > 0.90 |
| JSON compliance rate | Measure (likely 90-95%) | > 99.5% |
| Question relevance (human eval) | Measure | > 4.0/5.0 |

---

## 9. Complete Implementation Roadmap

```mermaid
gantt
    title Qwen 3.5 9B Fine-Tuning Roadmap
    dateFormat  YYYY-MM-DD
    
    section Phase 1: Pre-Training Fixes (Days 1-3)
    Standardize MODEL_NAME across all agents     :p1a, 2026-08-07, 1d
    Fix Ollama timeouts (1s→30s in resume agent) :p1b, 2026-08-07, 1d
    Deploy base Qwen 3.5 9B on RTX 4090 via Ollama :p1c, 2026-08-07, 1d
    Add few-shot examples to existing prompts    :p1d, 2026-08-08, 2d
    Measure baseline metrics on current system   :p1e, after p1d, 1d
    
    section Phase 2: Dataset Creation (Days 4-10)
    Generate synthetic data via frontier model   :p2a, after p1e, 5d
    Expert validation of 10% sample              :p2b, after p2a, 3d
    Format to ChatML JSONL + train/val/test split :p2c, after p2b, 1d
    
    section Phase 3: Fine-Tuning (Day 11-12)
    Install Unsloth + dependencies on RTX 4090   :p3a, after p2c, 1d
    Run training (~75 min)                       :p3b, after p3a, 1d
    Export GGUF + register with Ollama            :p3c, after p3b, 1d
    
    section Phase 4: Evaluation (Days 13-15)
    Run post-FT metrics on held-out test set     :p4a, after p3c, 1d
    Compare baseline vs fine-tuned (ablation)    :p4b, after p4a, 1d
    Human evaluation (3 experts, 50 samples)     :p4c, after p4a, 2d
    
    section Phase 5: Deploy (Day 16)
    Update config to use fine-tuned model        :p5a, after p4b, 1d
    End-to-end integration test                  :p5b, after p5a, 1d
```

### Quick-Start Commands

```bash
# Day 1: Deploy base Qwen 3.5 9B
ollama pull qwen3.5:9b

# Day 11: Setup training environment
pip install --upgrade --force-reinstall --no-cache-dir unsloth unsloth_zoo
pip install trl datasets transformers>=5.0

# Day 11: Run training
python train_interview_model.py

# Day 12: Deploy fine-tuned model
ollama create interview-qwen3.5-9b -f Modelfile
ollama run interview-qwen3.5-9b

# Day 13: Run evaluation
python evaluate_model.py --model interview-qwen3.5-9b --test-set data/interview_test.jsonl
```

---

## 10. Open Questions

> [!IMPORTANT]
> These decisions will affect your training configuration:

1. **Multi-task or single-task LoRA?** Fine-tuning one adapter for ALL 7 tasks (recommended for simplicity) vs. separate adapters per task (better specialization but complex deployment). I recommend **one multi-task adapter** since Ollama can only serve one model variant at a time.

2. **Thinking mode in training data?** Should ~30% of samples include `<think>` traces (for eval tasks) while ~70% are direct outputs (for classification/generation)? Or all direct outputs?

3. **Do you want to co-locate training and inference?** Your RTX 4090 can't train (22 GB) AND serve Ollama simultaneously. Training needs to happen with Ollama stopped. Is that acceptable?

4. **Do you have API access to a frontier model for synthetic data generation?** GPT-4o, Claude, or Gemini Pro API access is needed for Phase 2.
