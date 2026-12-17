# On-Device VLM Agent for Logistics Robots

Jetson Orin Nano에서 Vision-Language Model(VLM)을 활용하여 한국어 작업 명령을 해석하고, 이미지 속 대상 물체를 식별한 뒤 작업 계획을 생성하고, 상태 기반 실행 정책에 따라 Mock 로봇 Tool을 호출하는 프로젝트입니다.

물류로봇의 상위 의사결정 모듈을 목표로 하며, AI 모델의 추론 결과를 그대로 실행하지 않고 규칙 기반 검증, 행동 계획 생성, 상태 기반 승인 정책 및 Tool Dispatcher를 거치도록 설계했습니다.

> 개발 상태: Phase 4.3 완료 (2026-12-17). 고정 이미지 기반 대상 식별, 작업 계획 생성, 로컬 Mock Tool 실행, 로봇 상태 관리 및 상황별 사용자 승인까지 구현했습니다. TCP/JSON Mock Integration 및 실제 로봇 제어는 아직 구현하지 않았습니다.

## 1. 주요 기능

- Qwen3-VL-2B-Instruct GGUF 모델의 Jetson GPU 상주 추론
- llama.cpp 기반 OpenAI 호환 HTTP API 서버
- 한국어 자연어 명령의 의도(Intent), 대상(Target), 목적지(Destination) 추출
- 이미지 기반 블록 색상 및 위치 정보 해석
- JSON 응답 검증 및 요청 색상과 인식 색상의 일치 여부 검사
- 규칙 기반 행동 계획 생성 및 모호하거나 지원하지 않는 명령 차단
- 등록된 Tool의 인자·실행 순서 검증 및 순차 호출, 실패 시 후속 작업 중단
- RobotState 기반 현재 위치·물체 보유 상태 관리 및 작업 가능성 사전 검사
- Strict / Conditional 승인 정책과 수동 승인·자동 허용·재입력 요청·차단 분기
- 서버 및 Agent 실행 스크립트를 통한 반복 개발 환경 구성

## 2. 시스템 아키텍처


```mermaid
flowchart TD
    U["한국어 자연어 명령"] --> I["Intent Parser"]
    I --> R{"명령 유형"}

    R -->|"query / pick / deliver"| V["VLM 대상 식별"]
    R -->|"move / return_home / unknown"| P["Rule-based Planner"]

    V --> C["Rule-based Validation"]
    C --> P

    I -->|"필수 정보 누락"| L["재입력 요청"]

    P -->|"물리 작업"| D["계획 형식 및 인자 검증"]
    D --> A["Approval Policy"]
    P -->|"질문 또는 거부된 계획"| A

    ST["Robot State"] --> A

    A -->|"정보 조회"| Q["한국어 정보 응답"]
    A -->|"clarify"| L
    A -->|"reject"| X["실행 차단"]

    A -->|"require_approval"| H["사용자 승인"]
    H -->|"거부"| X
    H -->|"승인"| T["Tool Dispatcher"]

    A -->|"auto_execute"| T

    T --> B["Local Mock Robot Tools"]
    B -->|"상태 갱신"| ST
    B -->|"실패"| F["후속 작업 중단"]

    B -.-> N["TCP/JSON Robot Server - Phase 4.4 예정"]

    S["llama-server - Qwen3-VL - CUDA"] --> I
    S --> V

    classDef ai fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef logic fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef approval fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef blocked fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    classDef future fill:#f1f5f9,stroke:#64748b,color:#334155,stroke-dasharray:5 5

    class I,V,S ai
    class C,P,D,A,T,B,ST logic
    class H approval
    class X,F blocked
    class N future
```


텍스트 추론과 이미지 추론은 동일한 VLM 서버를 사용합니다. 이동 및 복귀 명령에는 이미지 추론을 수행하지 않습니다. 행동 순서와 승인 정책은 Python 규칙 기반으로 처리하며, Dispatcher는 실행 직전에 계획과 정책을 재검증합니다. 현재 Tool Calling은 모델의 네이티브 함수 호출이 아니라 Python Planner 및 명시적 함수 registry 기반의 실행 방식입니다.

## 3. 프로젝트 구조

Jetson 작업 디렉터리 기준입니다. 벤치마크 및 실험 파일은 실제 백업본에 포함된 경우 함께 보관합니다.

```text
vlm_ws/
├── agent/
│   ├── vlm_client.py       # VLM HTTP API 클라이언트
│   ├── test_vlm_api.py     # 이미지 API 단독 테스트
│   ├── simple_agent.py     # 대상 식별, 프롬프트, JSON 및 색상 검증
│   ├── intent_parser.py    # 자연어 의도 및 목적지 해석
│   ├── planner.py          # 규칙 기반 행동 계획 생성
│   ├── robot_state.py      # 위치, 보유 물체, 마지막 작업 상태
│   ├── tools.py            # 로컬 Mock 집기·이동·내려놓기
│   ├── dispatcher.py       # Tool 등록, 검증, 권한 확인 및 순차 실행
│   ├── approval.py         # 사용자 승인 입력 처리
│   ├── approval_policy.py  # 상태 기반 승인 정책
│   ├── test_tools.py       # Mock Tool 테스트
│   ├── test_dispatcher.py  # Dispatcher 테스트
│   ├── test_approval_policy.py # 승인 정책 테스트
│   ├── test_authorization.py   # 실행 권한 테스트
│   └── agent_main.py       # 통합 Agent 진입점
├── edge_test.py            # BF16 모델 배포 테스트
├── benchmark_bf16.py       # BF16 추론 성능 측정
├── run_server.sh           # llama-server 실행
├── run_agent.sh            # Agent 실행 및 서버 상태 확인
├── test.jpg                # 블록 인식용 테스트 이미지
├── results/                # 실험 결과 및 실행 로그
├── models/                 # 모델 가중치 (로컬 다운로드)
├── llama.cpp/              # 추론 엔진 (로컬 clone 및 빌드)
├── .gitignore
└── README.md
```

| 파일 | 상세 역할 |
| --- | --- |
| `vlm_client.py` | `requests` 기반 HTTP 통신. `chat_text()` 및 `chat_with_image()` 제공. 이미지를 Base64 data URI로 전달 |
| `test_vlm_api.py` | 서버의 이미지 입력 및 JSON 응답 확인 |
| `simple_agent.py` | 시각적 대상 식별 프롬프트, 정규표현식 기반 요청 색상 추출, JSON 파싱, 응답 검증 |
| `intent_parser.py` | 동일 VLM의 텍스트 추론으로 intent, target, destination 추출 및 허용 값 검증 |
| `planner.py` | 검증된 결과를 바탕으로 집기·이동·내려놓기 작업 순서 생성 |
| `robot_state.py` | 현재 위치, 보유 물체 색상, 마지막 작업을 메모리에서 관리 |
| `tools.py` | `pick_object`, `navigate`, `place_object` Mock 함수 및 상태 갱신 |
| `dispatcher.py` | 함수 registry, 인자·순서·Intent 검증, 승인 정책 재검증, 실패 시 후속 작업 중단 |
| `approval.py` | CLI 사용자 승인 및 취소 처리 |
| `approval_policy.py` | Strict/Conditional 정책, 가상 상태 기반 사전조건 검사 및 실행 분기 |
| `test_tools.py` | 정상·실패 Tool 동작 및 상태 검증 (8건) |
| `test_dispatcher.py` | 계획 검증, 승인, 순차 실행 및 실패 처리 (8건) |
| `test_approval_policy.py` | 상태별 승인 정책과 상태 불변성 검증 (15건) |
| `test_authorization.py` | 수동/자동 실행 권한 및 우회 차단 검증 (8건) |
| `agent_main.py` | Intent → Vision → Validation → Planner → Policy → Approval → Dispatcher 통합 및 결과 출력 |
| `edge_test.py` | Transformers 기반 BF16 모델 로딩 및 추론 확인 |
| `benchmark_bf16.py` | BF16 로딩·추론 시간 및 메모리 측정 |
| `run_server.sh` | GGUF 모델과 mmproj를 사용해 CUDA 서버 실행, 로그 저장 |
| `run_agent.sh` | 가상환경 및 UTF-8 설정, 서버 health 검사, 통합 Agent 실행 |

## 4. 검증 환경

| 항목 | 환경 |
| --- | --- |
| Hardware | NVIDIA Jetson Orin Nano Super Developer Kit, 8GB |
| Storage | microSD 256GB |
| OS | Ubuntu 22.04.5 LTS (aarch64) |
| JetPack / L4T | 6.2.3+b81 / 36.5.2 |
| Kernel | 5.15.199-tegra |
| Power mode | 25W |
| CUDA | 12.6.68, Compute Capability 8.7 |
| TensorRT / cuDNN | 10.3.0 / 9.3.0 |
| Python | 3.10.12 |
| Virtual environment | `~/venvs/jetson_ai` |
| Project path | `~/ssafy_ws/vlm_ws` |
| Inference engine | llama.cpp (CUDA) |
| Model | Qwen3-VL-2B-Instruct GGUF Q4_K_M + FP16 mmproj |
| API | `http://127.0.0.1:8080` |

## 5. Jetson 환경 구축

이미 동일한 JetPack 환경이 구축되어 있다면 OS 재설치 없이 5.3부터 진행합니다. 아래는 2026-12-16~17에 검증한 환경을 재현하기 위한 절차이며, 새 장치에서 전체 절차를 다시 실행한 것은 아닙니다.

### 5.1. JetPack 설치

1. 기존 데이터를 백업합니다. SD 카드 이미지 플래싱은 기존 데이터를 삭제합니다.
2. [NVIDIA JetPack 6.2.1](https://developer.nvidia.com/embedded/jetpack-sdk-621)의 Orin Nano SD Card Image를 준비합니다.
3. balenaEtcher 등으로 microSD에 이미지를 기록하고 Jetson을 부팅합니다.
4. Ubuntu 초기 설정 및 네트워크 연결을 완료합니다.

실제 개발 장치는 호환되는 QSPI 펌웨어가 이미 설치되어 있었습니다. 다른 장치에서는 NVIDIA의 공식 설치 및 펌웨어 절차를 먼저 확인해야 합니다.

### 5.2. JetPack 6.2.3 / L4T 36.5.2로 업그레이드 (당시 수행한 절차)

```bash
cat /etc/nv_tegra_release
uname -r
sudo nvbootctrl dump-slots-info
sudo cp /etc/apt/sources.list.d/nvidia-l4t-apt-source.list \
    /etc/apt/sources.list.d/nvidia-l4t-apt-source.list.bak
sudo nano /etc/apt/sources.list.d/nvidia-l4t-apt-source.list
```

NVIDIA APT 저장소의 기존 `common`, `t234`, `ffmpeg` 항목에서 릴리스 `r36.4`를 `r36.5`로 변경했습니다. 다른 URL 및 설정은 유지합니다. 이 절차는 해당 릴리스 경로에 적용한 기록으로, 향후 버전이나 다른 초기 환경에 그대로 적용하지 않습니다.

```bash
sudo apt update
apt-cache policy nvidia-jetpack nvidia-l4t-core
sudo apt -s dist-upgrade
```

당시 후보는 JetPack `6.2.3+b81`, L4T `36.5.2-20260716114719`였습니다. 후보 버전과 예상 패키지 변경을 확인한 뒤 진행하며, 예상하지 못한 제거 또는 릴리스 변경이 있으면 중단합니다. 안정적인 전원과 네트워크를 확보합니다.

```bash
sudo apt dist-upgrade
sudo dpkg --audit
sudo apt-get check
sudo reboot
```

재부팅 후 L4T 및 부트 슬롯을 확인하고 SDK 메타패키지를 설치합니다.

```bash
cat /etc/nv_tegra_release
sudo nvbootctrl dump-slots-info
sudo apt -s install nvidia-jetpack
sudo apt install nvidia-jetpack
sudo dpkg --audit
sudo apt-get check
sudo reboot
```

최종 확인:

```bash
dpkg-query -W nvidia-jetpack nvidia-l4t-core
uname -r
sudo nvbootctrl dump-slots-info
sudo nvpmodel -q
systemctl --failed
free -h
```

### 5.3. 기본 개발 도구 및 SSH

```bash
sudo apt update
sudo apt install git git-lfs curl wget nano vim tmux htop tree unzip \
    build-essential cmake pkg-config libssl-dev \
    python3-pip python3-venv python3-dev openssh-server
sudo systemctl enable --now ssh
hostname -I
```

개발 PC에서 Jetson에 접속하는 경우 (사용자명과 IP를 실제 값으로 교체):

```bash
ssh <JETSON_USER>@<JETSON_IP>
```

CUDA 경로를 설정합니다. 지속적으로 사용할 경우 `~/.bashrc`에 중복되지 않게 추가합니다.

```bash
export PATH=/usr/local/cuda-12.6/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/cuda-12.6/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
nvcc --version
cmake --version
```

### 5.4. 프로젝트 코드 및 Python 가상환경

GitHub 저장소를 복제합니다. 아래 URL은 실제 저장소 주소로 교체해야 합니다. 이미 파일을 복사한 경우 clone 단계는 생략합니다.

```bash
mkdir -p ~/ssafy_ws
cd ~/ssafy_ws
git clone <GITHUB_REPOSITORY_URL> vlm_ws
cd vlm_ws

python3 -m venv --system-site-packages ~/venvs/jetson_ai
source ~/venvs/jetson_ai/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install requests huggingface_hub
```

위 패키지는 GGUF Agent 실행 및 모델 다운로드에 필요한 최소 Python 환경입니다. Agent의 VLM 추론은 Python PyTorch가 아니라 llama.cpp 서버에서 수행됩니다. Jetson에서 검증한 `requests`와 `huggingface_hub`의 정확한 버전은 별도로 기록할 것을 권장합니다.

### 5.5. 선택: BF16 벤치마크 및 추가 AI 개발 환경

GGUF Agent만 실행할 경우 이 절차는 필수가 아닙니다. BF16 실험과 추가 CV/TensorRT 개발을 재현할 때 사용합니다.

Jetson용 cuSPARSELt 0.8.1.1을 먼저 설치합니다.

```bash
mkdir -p ~/downloads
cd ~/downloads
wget https://developer.download.nvidia.com/compute/cusparselt/0.8.1/local_installers/cusparselt-local-tegra-repo-ubuntu2204-0.8.1_0.8.1-1_arm64.deb
sudo dpkg -i cusparselt-local-tegra-repo-ubuntu2204-0.8.1_0.8.1-1_arm64.deb
sudo cp /var/cusparselt-local-tegra-repo-ubuntu2204-0.8.1/*-keyring.gpg /usr/share/keyrings/
sudo apt update
sudo apt install cusparselt-cuda-12
ldconfig -p | grep -i cusparselt
```

```bash
source ~/venvs/jetson_ai/bin/activate
python -m pip install numpy==1.26.4
python -m pip install torch==2.8.0 torchvision==0.23.0 \
    --index-url https://pypi.jetson-ai-lab.io/jp6/cu126
python -m pip install transformers==4.57.1 accelerate==1.15.0 \
    Pillow==12.3.0 scipy==1.15.3 onnx==1.17.0 cffi
python -c 'import torch; print(torch.__version__, torch.cuda.is_available()); assert torch.cuda.is_available()'
```

기존 APT OpenCV(4.8.0) 및 TensorRT Python 바인딩은 `--system-site-packages` 환경에서 사용합니다. `opencv-python`으로 시스템 OpenCV를 덮어쓰지 않습니다. BF16 모델을 사용할 경우 `Qwen/Qwen3-VL-2B-Instruct` 가중치를 별도로 다운로드하고 벤치마크 코드의 경로를 확인해야 합니다.

## 6. llama.cpp CUDA 빌드 및 모델 준비

### 6.1. llama.cpp 빌드

```bash
cd ~/ssafy_ws/vlm_ws
git clone https://github.com/ggml-org/llama.cpp.git
cd llama.cpp
git checkout 0da2b846c5ab3a009f8ee022e065c95a3c4f4ac4

cmake -S . -B build \
    -DCMAKE_BUILD_TYPE=Release \
    -DGGML_CUDA=ON \
    -DCMAKE_CUDA_ARCHITECTURES=87 \
    -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.6/bin/nvcc \
    -DCUDAToolkit_ROOT=/usr/local/cuda-12.6 \
    -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_EXAMPLES=OFF \
    -DLLAMA_BUILD_TOOLS=ON \
    -DLLAMA_BUILD_SERVER=ON

cmake --build build --config Release -j 2
```

8GB 공유 메모리 환경을 고려해 빌드 병렬도를 2로 설정했습니다. 기존 빌드가 있다면 사용 중인 commit 및 CUDA 설정을 먼저 확인합니다.

```bash
ls -l build/bin/llama-server build/bin/llama-mtmd-cli
git rev-parse HEAD
```

### 6.2. GGUF 모델 다운로드

모델은 [Qwen/Qwen3-VL-2B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF)에서 제공하는 사전 양자화 파일을 사용합니다. 별도 파인튜닝이나 자체 PTQ는 수행하지 않았습니다.

```bash
source ~/venvs/jetson_ai/bin/activate
cd ~/ssafy_ws/vlm_ws

hf download Qwen/Qwen3-VL-2B-Instruct-GGUF \
    Qwen3VL-2B-Instruct-Q4_K_M.gguf \
    mmproj-Qwen3VL-2B-Instruct-F16.gguf \
    --local-dir models/Qwen3-VL-2B-Instruct-GGUF
```

```text
models/Qwen3-VL-2B-Instruct-GGUF/
├── Qwen3VL-2B-Instruct-Q4_K_M.gguf
└── mmproj-Qwen3VL-2B-Instruct-F16.gguf
```

두 파일 모두 필요합니다. 모델 revision hash는 아직 기록되지 않았으므로 완전히 동일한 파일을 재현하려면 원본 파일의 SHA-256과 다운로드 revision을 별도로 보존하는 것이 좋습니다.

### 6.3. 단독 이미지 추론 확인 (선택)

서버를 실행하기 전에 테스트합니다. `test.jpg`는 저장소 루트에 있어야 합니다.

```bash
cd ~/ssafy_ws/vlm_ws
unset GGML_CUDA_ENABLE_UNIFIED_MEMORY

./llama.cpp/build/bin/llama-mtmd-cli \
    -m models/Qwen3-VL-2B-Instruct-GGUF/Qwen3VL-2B-Instruct-Q4_K_M.gguf \
    --mmproj models/Qwen3-VL-2B-Instruct-GGUF/mmproj-Qwen3VL-2B-Instruct-F16.gguf \
    --image test.jpg \
    -p 'Count the colored blocks and identify their colors. Return only JSON with keys count and colors.' \
    -ngl 99 -c 4096 -n 128 --temp 0 --seed 42
```

## 7. 전체 실행 방법

### 7.1. 실행 스크립트 사용 (권장)

Jetson에서 터미널 두 개를 사용합니다. SSH로 개발하는 경우에도 Jetson에 접속한 세션 두 개에서 실행합니다.

최초 1회 실행 권한 부여:

```bash
cd ~/ssafy_ws/vlm_ws
chmod +x run_server.sh run_agent.sh
bash -n run_server.sh
bash -n run_agent.sh
```

터미널 1 — 서버 실행:

```bash
cd ~/ssafy_ws/vlm_ws
./run_server.sh
```

터미널 2 — 서버 로딩이 끝난 뒤 Agent 실행:

```bash
cd ~/ssafy_ws/vlm_ws
curl -fsS http://127.0.0.1:8080/health
./run_agent.sh
```

정상 health 응답: `{"status":"ok"}`.

```text
===== Robot Agent Started =====
Input image: /home/<USER>/ssafy_ws/vlm_ws/test.jpg
Mode: Mock Tool Execution
Approval mode: conditional

사용 가능한 시스템 명령:
  status : 현재 로봇 상태 확인
  policy : 현재 승인 정책 확인
  exit   : Agent 종료

작업 명령을 입력하세요:
```

서버 터미널은 Agent 사용 중 유지합니다. Agent 코드를 수정할 때에는 서버를 유지한 채 Agent만 재실행할 수 있습니다.

### 7.2. 직접 실행 (스크립트 없이)

터미널 1:

```bash
source ~/venvs/jetson_ai/bin/activate
cd ~/ssafy_ws/vlm_ws
mkdir -p results/agent
unset GGML_CUDA_ENABLE_UNIFIED_MEMORY
set -o pipefail

./llama.cpp/build/bin/llama-server \
    -m models/Qwen3-VL-2B-Instruct-GGUF/Qwen3VL-2B-Instruct-Q4_K_M.gguf \
    --mmproj models/Qwen3-VL-2B-Instruct-GGUF/mmproj-Qwen3VL-2B-Instruct-F16.gguf \
    --mmproj-offload \
    -ngl 99 -c 4096 -np 1 \
    --host 127.0.0.1 --port 8080 \
    --alias qwen3-vl-2b \
    2>&1 | tee -a results/agent/llama_server.log
```

| 옵션 | 설명 |
| --- | --- |
| `--mmproj-offload` | 멀티모달 모델 GPU 오프로딩 |
| `-ngl 99` | 가능한 모델 레이어 GPU 오프로딩 |
| `-c 4096` | 컨텍스트 길이 |
| `-np 1` | 병렬 처리 슬롯 1개 |
| `--host 127.0.0.1` | Jetson 로컬 인터페이스에만 바인딩 |
| `--alias qwen3-vl-2b` | 클라이언트에서 사용하는 모델 식별자 |

터미널 2:

```bash
source ~/venvs/jetson_ai/bin/activate
cd ~/ssafy_ws/vlm_ws
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8

curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/v1/models
python -u agent/agent_main.py
```

서버의 loopback 바인딩은 외부 PC의 직접 API 접속을 허용하지 않습니다. 현재 검증은 Jetson 내부에서 이루어졌으며, 외부 PC 개발 시 SSH 포트 포워딩 등의 별도 설정과 검증이 필요합니다.

### 7.3. 개별 모듈 테스트

서버가 실행 중이고 가상환경이 활성화된 상태에서 진행합니다.

```bash
python agent/test_vlm_api.py
python agent/simple_agent.py
python agent/intent_parser.py
python agent/agent_main.py
```

문법 검사:

```bash
python -m tabnanny agent/
python -m compileall -q agent/
```

실시간 리소스 확인은 별도 터미널에서 `tegrastats`를 실행합니다.

### 7.4. Mock Tool 및 실행 정책 테스트 (서버 불필요)

```bash
source ~/venvs/jetson_ai/bin/activate
cd ~/ssafy_ws/vlm_ws
python -u agent/test_tools.py && \
python -u agent/test_dispatcher.py && \
python -u agent/test_approval_policy.py && \
python -u agent/test_authorization.py
```

총 39개 테스트를 실행합니다. `assert` 검증을 사용하는 코드이므로 `python -O` 옵션은 사용하지 않습니다.

### 7.5. 승인 모드 설정

`agent/agent_main.py`의 `APPROVAL_MODE` 값을 변경한 뒤 Agent만 재실행합니다.

```python
APPROVAL_MODE = "conditional"  # Mock 환경 전용 자동 이동 허용
# APPROVAL_MODE = "strict"     # 모든 물리 작업에 수동 승인 요구
```

현재 설정은 파일에서 직접 변경하는 방식이며 `policy` 명령은 조회만 수행합니다. 아래 예시는 conditional 모드를 기준으로 합니다. 실제 로봇과 연동할 때는 strict를 기본으로 하고 별도 안전 검증을 적용해야 합니다.

### 7.6. 종료 및 재실행

- Agent: `exit`, `quit`, `종료` 또는 `Ctrl+C`
- 서버: 서버 터미널에서 `Ctrl+C`
- Agent 코드 수정: 서버 유지 후 `./run_agent.sh` 재실행
- Jetson 재부팅: `./run_server.sh` → health 확인 → `./run_agent.sh`

## 8. 지원 명령 및 결과 예시

| Intent | 명령 예시 | 처리 결과 |
| --- | --- | --- |
| `query` | 가장 왼쪽 블록 색깔이 뭐야? | 시각 정보 응답 (공간 인식 오류 가능) |
| `pick` | 빨간색 블록을 집어줘 | 승인 후 Mock 집기 |
| `deliver` | 파란색 블록을 A 구역으로 옮겨줘 | 승인 후 Mock 집기 → 이동 → 내려놓기 |
| `move` | B 구역으로 이동해 | 상태 및 모드에 따른 Mock 이동, 이미지 추론 생략 |
| `return_home` | 원래 위치로 돌아가 | 상태 및 모드에 따른 Mock HOME 복귀 |
| `unknown` | 오늘 날씨 어때? | 작업 거부 |

현재 지원 색상은 red, blue, yellow, green이며 목적지는 A, B, P1, HOME입니다. 목적지 ID는 임시 개발 설정으로 실제 로봇의 맵 좌표와 연결되어 있지 않습니다.

### 8.1. 행동 계획 예시

입력: `파란색 블록을 A 구역으로 옮겨줘`

```json
{
  "status": "ready",
  "intent": "deliver",
  "requires_approval": true,
  "steps": [
    {"tool": "pick_object", "arguments": {"color": "blue"}, "step": 1},
    {"tool": "navigate", "arguments": {"destination": "A"}, "step": 2},
    {"tool": "place_object", "arguments": {}, "step": 3}
  ]
}
```

Tool 이름은 `RobotTools`의 Mock 함수에 매핑됩니다. 현재 `requires_approval: true`는 물리 작업 계획임을 나타내는 기존 Planner 계약이며, 실제 수동 승인 필요 여부는 Approval Policy에서 별도로 결정합니다. 승인 후 Dispatcher는 순서대로 Tool을 실행하고 결과 및 RobotState를 기록합니다.

### 8.2. 잘못된 VLM 응답 검증 사례

입력: `주황색 블록을 집어줘`

VLM 원본 응답:

```json
{"status": "found", "color": "yellow"}
```

Agent 검증 결과:

```json
{
  "requested_color": "orange",
  "detected_color": "yellow",
  "status": "not_found",
  "color": null,
  "reason": "unsupported_color"
}
```

요청 색상은 Python 정규표현식 기반으로 독립 추출합니다. 지원하지 않는 색상이나 인식 색상 불일치가 발생하면 작업 계획을 생성하지 않습니다. 이 검증은 제한된 색상 어휘를 전제로 하며 모든 자연어 문맥이나 실제 물체 위치를 검증하는 것은 아닙니다.

### 8.3. 상태 기반 승인 정책

| 상황 | Strict | Conditional (Mock 전용) |
| --- | --- | --- |
| 상태 확인, 정상 정보 조회 | 자동 응답 | 자동 응답 |
| 빈 상태의 단일 이동 또는 HOME 복귀 | 수동 승인 | 자동 허용 |
| 물체를 들고 이동 또는 복귀 | 수동 승인 | 수동 승인 |
| 집기, 배송, 유효한 내려놓기 계획 | 수동 승인 | 수동 승인 |
| 이미 물체 보유 중 추가 집기, 빈 상태 내려놓기 | 차단 | 차단 |
| 모호한 대상, 필수 정보 누락 | 재입력 요청 | 재입력 요청 |
| 미지원 대상 또는 명령 | 차단 | 차단 |

`place_object`는 배송 계획에서 호출할 수 있지만 단독 자연어 `place` Intent는 아직 지원하지 않습니다. 정보 조회는 Tool을 실행하지 않습니다.

정책 결과의 `action`은 `auto_execute`, `require_approval`, `clarify`, `reject` 중 하나입니다. 사전조건 검사는 임시 물체 보유 상태를 사용하여 실제 상태를 변경하지 않고 계획의 실행 가능성을 확인합니다.

Dispatcher는 전체 계획의 Tool 이름, 인자, 순서 및 Intent 일치 여부를 검증하고 실행 직전 정책을 다시 평가합니다. 결과의 `authorization`은 `manual`, `automatic`, `none`으로 구분합니다. `status`는 실행 단계에서 `completed`, `cancelled`, `failed`, `rejected`로 반환될 수 있으며 재입력 요청은 Agent에서 `clarification_required`로 처리합니다.

### 8.4. 실행 및 상태 변화 예시 (Conditional)

아래는 현재 코드의 기대 동작 예시입니다. 동일한 Agent 프로세스에서 순서대로 실행합니다.

| 입력 | 승인 입력 | 결과 / 상태 |
| --- | --- | --- |
| `status` | 없음 | HOME / null |
| A 구역으로 이동해 | 없음 | automatic, A / null |
| 파란색 블록을 A 구역으로 옮겨줘 | n | cancelled, A / null 유지 |
| 빨간색 블록을 집어줘 | y | manual, A / red |
| 노란색 블록을 집어줘 | 없음 | rejected / already_holding, A / red 유지 |
| B 구역으로 이동해 | y | manual, B / red |
| 주황색 블록을 집어줘 | 없음 | rejected / not_found |
| 원래 위치로 돌아가 | y | manual, HOME / red |

배송 성공 시 최종 상태 예시:

```json
{
  "location": "A",
  "held_object": null,
  "last_action": "place_object"
}
```

이동 실패 시 후속 내려놓기를 실행하지 않으며, 이미 집은 물체의 Mock 보유 상태를 유지합니다. `status`로 현재 상태를 확인할 수 있습니다. 재입력 요청은 이전 명령을 기억하는 대화형 보완 방식이 아니라 전체 명령을 다시 입력받는 방식입니다.

## 9. 실험 및 검증 결과

### 9.1. Jetson 모델 배포 비교

동일 이미지 및 프롬프트에서 독립 프로세스 실행 3회씩 측정한 2026-12-17 실험입니다.

| 항목 | Transformers BF16 | llama.cpp GGUF Q4_K_M |
| --- | ---: | ---: |
| 평균 전체 실행 시간 (프로세스 wall time) | 82.88s | 20.07s |
| 시스템 최대 RAM 사용량 (tegrastats) | 6,799 MB | 5,108 MB |

GGUF 실행은 평균 wall time 기준 약 4.13배 빨랐고, 관측된 시스템 최대 RAM은 약 24.9% 감소했습니다. 이 비교에는 런타임 및 정밀도 차이가 동시에 포함되어 있으며, 순수 양자화 효과나 상주 API의 응답 속도를 의미하지 않습니다. 정량적인 양자화 정확도 비교는 아직 수행하지 않았습니다.

### 9.2. Phase 4.2 통합 Agent 테스트

| 항목 | 결과 |
| --- | --- |
| Intent Parser 기초 테스트 | 8/8 기대 결과 충족 |
| 통합 Agent 처리 흐름 | 10/10 정상 처리 또는 차단 |
| 통합 Agent 전체 기대 결과 | 9/10 (공간 인식 오류 1건) |
| 평균 전체 처리 시간 | 1.326s (시간 측정 9건) |
| 관측 전체 처리 시간 범위 | 0.704~1.718s |

고정 테스트 이미지, 모델 상주, 일부 프롬프트 예시와 동일한 입력으로 진행한 소규모 테스트입니다. 캐시 효과가 포함될 수 있으며 실시간 카메라 환경의 성능 또는 일반화 정확도를 보장하지 않습니다.

### 9.3. Phase 4.3 로컬 Mock 실행 및 승인 검증

| 테스트 | 결과 |
| --- | --- |
| Mock Tool | 8/8 |
| Dispatcher | 8/8 |
| Approval Policy | 15/15 |
| Authorization | 8/8 |
| 최종 단독 테스트 합계 | 39/39 (사용자 성공 보고 기준) |
| Phase 4.3 초기 통합 테스트 | 11/11 기대 동작 충족 (실행 로그 기준) |
| Conditional / Strict 통합 | 성공 보고 (최종 상세 로그 미확보) |

초기 통합 로그에서 배송 성공, 사용자 승인 거부 시 상태 유지, 중복 집기 차단, 색상 불일치 차단 및 HOME 복귀를 확인했습니다. 이후 4.3.7에서는 중복 집기를 승인 요청 이전에 차단하고, 빈 상태 이동의 조건부 자동 허용과 수동 승인 구분을 추가했습니다. 최종 단독 및 모드별 통합 테스트의 전체 원본 로그는 별도로 보존하는 것을 권장합니다. 테스트 결과는 제한된 Mock 시나리오에 대한 것이며 실제 하드웨어의 성공률을 의미하지 않습니다.

## 10. 제한 사항 및 후속 개발

- 현재 `test.jpg`를 사용하는 고정 이미지 기반 테스트입니다.
- VLM이 좌우 위치나 순서(왼쪽에서 두 번째 등)를 잘못 판단할 수 있습니다. 향후 OpenCV/YOLO 중심 좌표 기반 공간 연산 Tool로 보완할 예정입니다.
- 색상 추출은 제한된 어휘의 정규표현식 매칭이며 부정문, 복합 명령 및 임의 물체에는 한계가 있습니다.
- 로봇 위치와 물체 보유 상태는 메모리상의 Mock 상태이며 재실행하면 HOME / null로 초기화됩니다. 실제 집기 좌표, 센서 피드백 및 작업 성공 여부와는 연결되지 않았습니다.
- 고정 이미지에는 Mock 집기·배송 결과가 반영되지 않습니다. 단독 내려놓기 자연어 Intent와 자동 복구는 아직 미구현입니다.
- 승인 기능은 CLI 기반이며 GUI 및 Multi-turn 문맥 보완은 미구현입니다.
- 승인 정책 및 상태 사전 검사는 실제 충돌 방지, 비상 정지, 경로 안전성 검증을 대체하지 않습니다. Conditional 자동 이동은 현재 Mock 환경 전용입니다.
- TCP/JSON 통신, 원격 장치 응답 검증, Timeout 처리 및 ROS2/실물 연동은 후속 작업입니다.

| Phase | 내용 | 상태 |
| --- | --- | --- |
| 1 | PC VLM 추론 베이스라인 | 완료 |
| 2 | Zero-shot 벤치마크 및 모델 후보 선정 | 완료 |
| 3 | Jetson BF16/GGUF 배포 및 성능 비교 | 완료 |
| 4.1 | 로컬 llama-server API 검증 | 완료 |
| 4.2 | Intent Parser, Vision, Validation, Planner 통합 | 기초 구현 완료 |
| 4.3 | 로컬 Mock Tool, Dispatcher, RobotState, 사용자 승인 및 상황별 승인 정책 | 완료 |
| 4.4 | TCP/JSON Mock Robot Server 및 Client/Adapter 통합, 통신 실패 검증 | 예정 |
| 이후 | 실제 카메라 및 TCP/ROS2 로봇 제어 통합 | 예정 |

## 11. GitHub 관리 및 재현성

직접 작성한 소스, 실행 스크립트, 공개 가능한 테스트 이미지, 실험 보고서 및 선별한 결과를 관리합니다. 다운로드 가능한 모델 및 추론 엔진은 저장소에 포함하지 않습니다.

권장 `.gitignore`:

```gitignore
__pycache__/
*.pyc
.venv/
venv/
models/
llama.cpp/
*.gguf
*.safetensors
*.bin
*.tar.gz
*_backup.py
.env
.env.*
*.pem
*.key
*.log
```

원본 실험 로그는 별도 백업으로 보관하고 공개할 로그는 개인정보, 내부 IP, 인증 정보 및 팀 내부 자료를 검토한 뒤 선별합니다. 모델 및 llama.cpp 원본 라이선스는 각 upstream 저장소를 따르며, 팀 코드 및 이미지 공개 권한도 확인해야 합니다.

추가 환경 기록 (선택):

```bash
source ~/venvs/jetson_ai/bin/activate
python -m pip freeze --local > jetson_ai_requirements_snapshot.txt
dpkg-query -W > system_packages_snapshot.txt
git -C llama.cpp rev-parse HEAD
sha256sum models/Qwen3-VL-2B-Instruct-GGUF/*.gguf
```

패키지 snapshot은 환경 기록용이며, Jetson 전용 PyTorch 인덱스나 시스템 라이브러리 설치를 대체하지 않습니다.

## 12. 참고 자료

- [NVIDIA JetPack 6.2.1](https://developer.nvidia.com/embedded/jetpack-sdk-621)
- [NVIDIA Jetson Linux Developer Guide](https://docs.nvidia.com/jetson/archives/)
- [llama.cpp](https://github.com/ggml-org/llama.cpp)
- [Qwen3-VL-2B-Instruct GGUF](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF)

본 문서는 2026-12-16 Jetson 환경 구축 기록, 2026-12-17 엣지 배포 비교 보고서, Phase 4.2 및 Phase 4.3 실행 로그와 최종 테스트 성공 보고를 기반으로 갱신했습니다. 설치 절차는 기존 검증 기록을 유지했으며 새 장치에서 전체 재현을 수행한 것은 아닙니다.
