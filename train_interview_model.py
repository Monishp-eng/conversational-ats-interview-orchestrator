# train_interview_model.py
# Qwen 2.5 Coder 7B Instruct — 4-bit QLoRA base + BF16 LoRA adapters — RTX 4090 (24 GB)

import torch
from unsloth import FastLanguageModel
from trl import SFTTrainer
from transformers import TrainingArguments
from datasets import load_dataset

# ============================================================
# 1. Load Model — 4-bit QLoRA (NF4 quantized base)
# ============================================================
print("Loading unsloth/DeepSeek-R1-Distill-Qwen-32B-bnb-4bit with 4-bit quantization...")
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="unsloth/DeepSeek-R1-Distill-Qwen-32B-bnb-4bit",
    max_seq_length=2048,
    dtype=torch.bfloat16,      # BF16 for LoRA adapter computation
    load_in_4bit=True,         # 4-bit NF4 quantized base (~18 GB)
)

print(f"GPU: {torch.cuda.get_device_name(0)}")
print(f"VRAM Total: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
print(f"VRAM Used After Model Load: {torch.cuda.memory_allocated() / 1e9:.2f} GB")

# ============================================================
# 2. Configure LoRA Adapters (BF16 precision)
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
print(f"VRAM Used After LoRA Setup: {torch.cuda.memory_allocated() / 1e9:.2f} GB")

# ============================================================
# 3. Load Dataset
# ============================================================
dataset = load_dataset("json", data_files={
    "train": "data/interview_train.jsonl",
    "validation": "data/interview_val.jsonl",
})

# Format standard ChatML messages into raw string texts for training
def formatting_func(examples):
    texts = [tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False) for msgs in examples["messages"]]
    return {"text": texts}

dataset = dataset.map(formatting_func, batched=True)

print(f"Train samples: {len(dataset['train']):,}")
print(f"Validation samples: {len(dataset['validation']):,}")

# ============================================================
# 4. Training Arguments — Tuned for RTX 4090 + 4-bit QLoRA
# ============================================================
training_args = TrainingArguments(
    output_dir="./checkpoints/qwen3.5-9b-interview-qlora",
    
    # Batch sizing — Pushed to absolute edge for 24GB VRAM
    per_device_train_batch_size=2,       # DANGEROUS: Pushes VRAM to ~23.9GB (risk of OOM)
    gradient_accumulation_steps=8,       # Effective batch = 16
    
    # Learning rate — slightly higher for QLoRA (adapters learn faster)
    learning_rate=2e-4,
    lr_scheduler_type="cosine",
    warmup_ratio=0.05,                   # 5% warmup steps
    
    # Epochs
    num_train_epochs=3,
    
    # Precision — BF16 for stable training
    fp16=False,
    bf16=True,                           # RTX 4090 supports BF16 natively
    
    # Optimizer
    optim="adamw_8bit",                  # 8-bit Adam saves memory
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
    dataset_text_field="text",           # Mapped formatted strings
    max_seq_length=2048,
    packing=True,                        # Sequence packing for efficiency
)

print("\n" + "=" * 60)
print("Starting QLoRA Fine-Tuning")
print("=" * 60)
print(f"Model:          unsloth/DeepSeek-R1-Distill-Qwen-32B-bnb-4bit")
print(f"LoRA Rank:      32")
print(f"LoRA Precision: BF16")
print(f"Max Seq Length: 2048")
print(f"Batch Size:     1 x 16 grad_accum = 16 effective")
print(f"Epochs:         3")
print(f"Learning Rate:  2e-4 (cosine schedule)")
print(f"VRAM at Start:  {torch.cuda.memory_allocated() / 1e9:.2f} GB")
print("=" * 60 + "\n")

trainer.train()

# ============================================================
# 6. Save LoRA Adapters
# ============================================================
model.save_pretrained("./final_model/lora_adapters")
tokenizer.save_pretrained("./final_model/lora_adapters")
print("LoRA adapters saved to ./final_model/lora_adapters/")

# ============================================================
# 7. Export Merged GGUF for Ollama Deployment
# ============================================================
print("Merging LoRA adapters into base model and exporting GGUF...")
model.save_pretrained_gguf(
    "./final_model/gguf",
    tokenizer,
    quantization_method="q4_k_m",        # 4-bit for inference
)
print("GGUF export complete → ./final_model/gguf/")
print("\nNext step: ollama create interview-qwen3.5-9b -f Modelfile")
