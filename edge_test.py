import time
import torch
from PIL import Image, ImageDraw
from transformers import (
    AutoProcessor,
    Qwen3VLForConditionalGeneration
)

MODEL_PATH = "/home/cjw/ssafy_ws/vlm_ws/models/Qwen3-VL-2B-Instruct"

# 1. 테스트 이미지 생성
image = Image.new("RGB", (640, 480), "white")
draw = ImageDraw.Draw(image)

draw.rectangle((80, 80, 180, 180), fill="red")
draw.rectangle((240, 80, 340, 180), fill="blue")
draw.rectangle((80, 260, 180, 360), fill="green")
draw.rectangle((240, 260, 340, 360), fill="yellow")

image.save("edge_test.png")

import transformers.modeling_utils as modeling_utils

# Jetson 환경에서 CUDA 메모리 사전 할당 우회
modeling_utils.caching_allocator_warmup = (
    lambda *args, **kwargs: None
)

# 2. 모델 로딩
print("[1] Loading model...", flush=True)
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

print(f"Load time: {time.perf_counter() - start:.3f}s")

# 3. 입력 전처리
print("[2] Preparing input...", flush=True)

messages = [
    {
        "role": "user",
        "content": [
            {"type": "image", "image": image},
            {
                "type": "text",
                "text": (
                    "Count the colored squares in the image "
                    "and identify their colors. "
                    "Return only JSON with keys count and colors."
                )
            }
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

# 4. 추론
print("[3] Running inference...", flush=True)

torch.cuda.reset_peak_memory_stats()
torch.cuda.synchronize()
start = time.perf_counter()

with torch.inference_mode():
    outputs = model.generate(
        **inputs,
        max_new_tokens=128,
        do_sample=False
    )

torch.cuda.synchronize()
elapsed = time.perf_counter() - start

# 5. 결과 디코딩
generated = outputs[:, inputs.input_ids.shape[1]:]

response = processor.batch_decode(
    generated,
    skip_special_tokens=True
)[0]

tokens = generated.shape[1]
peak_memory = torch.cuda.max_memory_allocated() / 1024**3

# 6. 결과 출력
print("\n===== Edge Inference Result =====")
print("Response:", response)
print(f"Generation time: {elapsed:.3f}s")
print(f"Generated tokens: {tokens}")
print(f"Tokens/s: {tokens / elapsed:.3f}")
print(f"Peak CUDA Memory: {peak_memory:.3f} GiB")
print("=================================")
