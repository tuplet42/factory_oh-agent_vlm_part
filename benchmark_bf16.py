
import time

total_start = time.perf_counter()

import torch
from PIL import Image
from transformers import (
    AutoProcessor,
    Qwen3VLForConditionalGeneration
)

MODEL_PATH = "models/Qwen3-VL-2B-Instruct"
IMAGE_PATH = "test.jpg"

PROMPT = (
    "Count the colored blocks and identify their colors. "
    "Return only JSON with keys count and colors."
)

torch.cuda.reset_peak_memory_stats()

# 1. 모델 로딩
start = time.perf_counter()

model = Qwen3VLForConditionalGeneration.from_pretrained(
    MODEL_PATH,
    dtype=torch.bfloat16,
    device_map={"": "cuda:0"},
    attn_implementation="sdpa",
    low_cpu_mem_usage=True,
    local_files_only=True
)

model.eval()

processor = AutoProcessor.from_pretrained(
    MODEL_PATH,
    local_files_only=True
)

torch.cuda.synchronize()
load_time = time.perf_counter() - start

# 2. 이미지 및 입력 전처리
start = time.perf_counter()

image = Image.open(IMAGE_PATH).convert("RGB")

messages = [
    {
        "role": "user",
        "content": [
            {"type": "image", "image": image},
            {"type": "text", "text": PROMPT}
        ]
    }
]

inputs = processor.apply_chat_template(
    messages,
    tokenize=True,
    add_generation_prompt=True,
    return_dict=True,
    return_tensors="pt"
).to("cuda")

torch.cuda.synchronize()
preprocess_time = time.perf_counter() - start

# 3. 추론
start = time.perf_counter()

with torch.inference_mode():
    outputs = model.generate(
        **inputs,
        max_new_tokens=128,
        do_sample=False
    )

torch.cuda.synchronize()
generation_time = time.perf_counter() - start

# 4. 결과 디코딩
start = time.perf_counter()

generated = outputs[:, inputs.input_ids.shape[1]:]

response = processor.batch_decode(
    generated,
    skip_special_tokens=True
)[0]

decode_time = time.perf_counter() - start

tokens = generated.shape[1]
peak_memory = torch.cuda.max_memory_allocated() / 1024**3

inference_time = (
    preprocess_time + generation_time + decode_time
)

total_time = time.perf_counter() - total_start

# 5. 결과 출력
print("\n===== BF16 Benchmark Result =====")
print("Response:", response)
print(f"Load time: {load_time:.3f}s")
print(f"Preprocess time: {preprocess_time:.3f}s")
print(f"Generation time: {generation_time:.3f}s")
print(f"Decode time: {decode_time:.3f}s")
print(f"Inference time: {inference_time:.3f}s")
print(f"Total time: {total_time:.3f}s")
print(f"Generated tokens: {tokens}")
print(f"Tokens/s: {tokens / generation_time:.3f}")
print(f"Peak CUDA Memory: {peak_memory:.3f} GiB")
print("=================================")

