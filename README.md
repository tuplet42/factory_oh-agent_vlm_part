# On-Device VLM Agent for Logistics Robots

Jetson Orin Nano에서 Vision-Language Model(VLM)을 활용하여 한국어 작업 명령을 해석하고, 이미지 속 대상 물체를 식별한 뒤 작업 계획을 생성하는 물류로봇 상위 의사결정 모듈입니다. 로컬 Mock Tool 실행과 팀의 Windows 기반 TCP/JSON 모의 공정 연동을 모두 지원합니다.

물류로봇의 상위 의사결정 모듈을 목표로 하며, AI 모델의 추론 결과를 그대로 실행하지 않고 규칙 기반 검증, 행동 계획 생성, 상태 기반 승인 정책 및 Tool Dispatcher를 거치도록 설계했습니다.

> 개발 상태: 소프트웨어 통합 기본 검증 완료 (2026-12-18). Jetson의 실제 VLM 추론 결과를 SSH/JSON으로 팀원 Windows Dispatcher에 전달하고, 사용자 승인 후 기존 TCP/JSON FSM에서 모의 배송 및 복귀를 확인했습니다. 실제 카메라 및 하드웨어 제어는 아직 미검증입니다.

## Simulation Demo

팀 프로젝트에서 구현한 물류로봇의 가상 배송 시뮬레이션입니다.
VLM Agent가 생성한 작업 계획이 적용될 물류 공정의
선별, 집기, 이동, 적재 및 복귀 과정을 시각적으로 보여줍니다.
[시뮬레이션 영상 보기](assets/simulation.mp4)

> 팀 프로젝트의 모의 공정 영상으로, 실제 VLM 추론 과정이나
> 물리 로봇의 제어 결과를 직접 보여주는 영상은 아닙니다.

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
- 계획 반환 전용 모드와 로컬 Mock 실행 모드 분리
- SSH 키 인증 기반 Windows → Jetson 원격 계획 요청 및 JSON 반환
- 팀원 Dispatcher의 계획 변환, Windows 승인 및 TCP/JSON FSM 기반 가상 장비 배송 연동
- 기존 팀원 통신 규격 및 서버·클라이언트 재사용 (팀원 코드 변경 없음)
- 서버 및 Agent 실행 스크립트를 통한 반복 개발 환경 구성


## 2. 시스템 아키텍처

```mermaid
flowchart TD
    W["Windows 자연어 입력"] -->|"SSH JSON"| I["Intent Parser"]
    U["Jetson 로컬 CLI"] --> I
    S["Jetson llama-server Qwen3-VL CUDA"] --> I
    S --> V["VLM 대상 식별"]
    I --> R{"이미지 추론 필요"}
    R -->|"query / pick / deliver"| V
    R -->|"move / return_home / unknown"| P["Rule-based Planner"]
    V --> C["Rule-based Validation"]
    C --> P
    P --> D["계획 및 인자 검증"]
    D --> M{"실행 모드"}
    M -->|"execute=false"| J["계획 JSON 반환"]
    J --> T["Windows Team Dispatcher"]
    T -->|"조회"| Q["정보 응답"]
    T -->|"지원 배송"| H["Windows 사용자 승인"]
    T -->|"거부"| X["실행 차단"]
    H -->|"승인"| N["팀 TCP/JSON Status Hub 및 FSM"]
    H -->|"미승인"| X
    N --> B["가상 장비 배송 및 복귀"]
    M -->|"execute=true"| A["Local Approval Policy"]
    ST["Local RobotState"] --> A
    A -->|"조회"| Q
    A -->|"거부 / 재입력"| X
    A -->|"수동 또는 조건부 자동 승인"| L["Local Tool Dispatcher"]
    L --> K["Local Mock Tools"]
    K --> ST
    K -->|"실패"| F["후속 작업 중단"]
```

텍스트 추론과 이미지 추론은 동일한 Jetson VLM 서버를 사용합니다. 이동 및 복귀 명령에는 이미지 추론을 수행하지 않습니다. Tool Calling은 모델의 네이티브 함수 호출이 아니라 Python Planner 및 명시적 함수 registry 기반의 실행 방식입니다.

### 2.1. 실행 모드

| 모드 | 호출 방식 | 승인 주체 | 실행 담당 |
| --- | --- | --- | --- |
| 팀 통합 (Planning Only) | `RobotAgent.process(command)` 또는 `process(command, execute=False)` | Windows 승인 UI | 팀원 Dispatcher 및 TCP/JSON FSM |
| 독립 실행 (Local Mock) | `process(command, execute=True)` | Jetson CLI 및 Approval Policy | Local Tool Dispatcher 및 RobotTools |

기본 호출은 계획만 반환합니다. 팀 통합 모드에서 유효한 물리 작업 계획은 `requires_approval: true`를 반환하며 Jetson에서 사용자 승인 및 Mock 작업을 수행하지 않습니다. 로컬 CLI의 `main()`은 명시적으로 `execute=True`를 전달하여 기존 Phase 4.3 동작을 유지합니다.

### 2.2. 통신 인터페이스 및 담당 구분

| 구간 | 방식 | 데이터 및 역할 |
| --- | --- | --- |
| Jetson Agent ↔ llama-server | HTTP, `127.0.0.1:8080` | OpenAI 호환 텍스트/이미지 추론 |
| Windows Dispatcher ↔ Jetson Agent | SSH, 기본 포트 22 | UTF-8 명령 JSON을 표준 입력으로 전달하고 계획 JSON을 표준 출력으로 수신 |
| Windows 모의 공정 ↔ 장비 클라이언트 | TCP, 기본 포트 8765 | LF로 구분한 UTF-8 JSON, 장비 상태 및 작업/단계 식별자, 완료 보고 등 |

팀 통신 코드의 기준은 [factory_oh/status_hub](https://github.com/quesi-human/factory_oh/tree/main/status_hub)입니다. 장비 제어 및 통신 FSM의 주체는 팀원 시스템입니다. Jetson Agent가 직접 장비 TCP 클라이언트를 호출하는 구조가 아닙니다.

- `team_dispatch.py`: SSH 호출, 계획 형식 검증, 허용된 도구 및 순서 검증, 팀 공정 형식 변환
- `team_drive.py` / `Start_Team_VLM.cmd`: Windows 모의 연동 UI 및 승인
- `server.py` / `client.py` / `fsm.py` / `mock_device.py`: 팀 통신 및 가상 장비 공정
- [TEAM_VLM.md](https://github.com/quesi-human/factory_oh/blob/main/status_hub/TEAM_VLM.md), [PROTOCOL.md](https://github.com/quesi-human/factory_oh/blob/main/status_hub/PROTOCOL.md): 연동 계약 및 장비 통신 규격

SSH 호출은 호스트 키 검증 및 비대화형 키 인증을 사용합니다. 팀원 어댑터에서 Agent의 진단 출력은 stderr로 분리하고 stdout에서 JSON을 수신합니다. 기존 팀 통신 구현을 재사용했으며, 실제 장비 연결 및 물리적 완료 판정은 후속 통합 범위입니다.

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
│   └── agent_main.py       # 통합 Agent 진입점 (계획 반환 / 로컬 실행)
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
| `agent_main.py` | Intent → Vision → Validation → Planner 및 계획 검증. 기본 호출은 계획 반환, 로컬 실행은 `execute=True`로 승인 및 Dispatcher 실행 |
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
| 통합 개발 PC | Windows 10, PowerShell, Python |
| 팀 모의 통합 | factory_oh / status_hub (SSH + TCP/JSON FSM) |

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
Approval mode: strict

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

서버의 loopback 바인딩은 외부 PC의 직접 API 접속을 허용하지 않습니다. Phase 4.4에서는 외부 PC가 SSH로 Jetson의 Python Agent를 호출하므로 llama-server 포트 공개 및 SSH 포트 포워딩이 필요하지 않습니다.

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
APPROVAL_MODE = "strict"       # 모든 물리 작업에 수동 승인 요구 (현재 기본값)
# APPROVAL_MODE = "conditional"  # Local Mock 전용 자동 이동 허용
```

현재 설정은 파일에서 직접 변경하는 방식이며 `policy` 명령은 조회만 수행합니다. 이 정책은 로컬 CLI 실행에 적용됩니다. 팀 통합 모드에서는 유효한 물리 작업에 항상 `requires_approval: true`를 반환하고 Windows에서 승인을 받습니다. 실제 로봇 연동에는 별도의 안전 검증이 필요합니다.

### 7.6. 종료 및 재실행

- Agent: `exit`, `quit`, `종료` 또는 `Ctrl+C`
- 서버: 서버 터미널에서 `Ctrl+C`
- Agent 코드 수정: 서버 유지 후 `./run_agent.sh` 재실행
- Jetson 재부팅: `./run_server.sh` → health 확인 → 로컬 모드라면 `./run_agent.sh`, 팀 통합 모드라면 Windows에서 계획 요청

### 7.7. Windows 팀 시스템 통합 실행 (Phase 4.4)

팀 저장소와 Jetson 저장소를 각각 유지합니다. 하드웨어 대신 팀원이 구현한 TCP Mock/FSM을 사용합니다.

#### (1) Windows에서 팀원 저장소 준비

PowerShell:

```powershell
cd $HOME\Documents
git clone https://github.com/quesi-human/factory_oh.git
cd factory_oh\status_hub

git rev-parse HEAD
python --version
python demo_fsm.py
python -m unittest test_team_dispatch test_drive_link -v
```

이미 clone했다면 기존 경로로 이동합니다. Python 3.9 이상이 필요하며 Windows UI용 OpenCV 의존성 설치는 팀원 [TEAM_VLM.md](https://github.com/quesi-human/factory_oh/blob/main/status_hub/TEAM_VLM.md) 안내를 따릅니다. 필요한 경우 해당 Windows Python 환경에서 아래를 실행합니다.

```powershell
python -m pip install -r requirements-vision.txt
```

팀원 연동 코드가 추가된 커밋은 `bf423de7878f56c0360a0ec7d2240941b346110f`입니다. 위 주소는 당시 확인한 연동 구현의 출처이며, 실제 실행한 clone의 HEAD는 별도 기록이 필요합니다.

#### (2) SSH 비대화형 인증 준비

Jetson과 Windows PC가 SSH 접속 가능한 네트워크에 있어야 합니다. Jetson에서 확인합니다.

```bash
hostname -I
ls -l ~/ssafy_ws/vlm_ws/run_server.sh
ls -l ~/ssafy_ws/vlm_ws/agent/agent_main.py
ls -l ~/ssafy_ws/vlm_ws/test.jpg
ls -l ~/venvs/jetson_ai/bin/python
```

Windows PowerShell에서 실제 Jetson 사용자명과 IP를 지정합니다. 아래 주소는 예시이므로 교체합니다.

```powershell
$Jetson = "cjw@192.168.0.20"
Get-ChildItem $HOME\.ssh
ssh $Jetson hostname
```

처음 접속할 때 Jetson의 호스트 키 지문을 신뢰할 수 있는 경로로 대조한 후 등록합니다. 기존 SSH 키가 있으면 재사용하고, 없으면 Ed25519 키를 생성합니다.

```powershell
ssh-keygen -t ed25519 -C "jetson-agent"
Get-Content "$HOME\.ssh\id_ed25519.pub" | ssh $Jetson "umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys"
```

공개키만 Jetson에 등록합니다. 개인키는 공유하거나 Git에 포함하지 않습니다. 암호로 보호된 개인키는 ssh-agent에 등록하여 비대화형 호출이 가능하게 설정합니다. 이미 공개키를 등록한 경우 중복 등록하지 않습니다.

```powershell
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes $Jetson hostname
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes $Jetson '~/venvs/jetson_ai/bin/python --version'
```

비밀번호 입력 없이 호스트명과 Python 버전이 출력되면 성공입니다. 팀원 어댑터는 기본 경로 `~/ssafy_ws/vlm_ws`와 `~/venvs/jetson_ai/bin/python`을 사용하므로 Jetson에서 이 경로를 유지합니다.

#### (3) Jetson에서 VLM 서버 실행

```bash
cd ~/ssafy_ws/vlm_ws
bash run_server.sh
```

별도 Jetson 터미널:

```bash
curl -fsS http://127.0.0.1:8080/health
```

정상 응답은 `{"status":"ok"}`입니다. Windows 팀 통합에서는 `run_agent.sh`를 별도로 실행하지 않아도 됩니다. SSH 요청마다 Python Agent가 호출됩니다.

#### (4) 계획 요청 및 변환 검증

Windows의 `factory_oh/status_hub`에서 실행합니다. 앞서 지정한 `$Jetson` 변수를 사용합니다.

```powershell
python -c "import json,sys; from team_dispatch import request; print(json.dumps(request(sys.argv[1], '빨간색 블록을 A 구역으로 옮겨줘'), ensure_ascii=False, indent=2))" $Jetson
```

`status=ready`, `intent=deliver`, `requires_approval=true`, 집기/이동/놓기의 3단계 `steps`가 반환되어야 합니다. 계획 요청 단계에서는 로봇 작업을 실행하지 않습니다.

```powershell
python -c "import json,sys; from team_dispatch import request,dispatch; plan=request(sys.argv[1], '빨간색 블록을 A 구역으로 옮겨줘'); print(json.dumps(dispatch(plan), ensure_ascii=False, indent=2))" $Jetson
```

정상 변환 결과의 `steps`에는 `skill=select`, `target=red`, `destination=A`가 포함됩니다. 이 호출도 계획 검증 및 변환이며 모의 장비 실행은 아닙니다.

#### (5) Windows UI 실행 및 승인

```powershell
.\Start_Team_VLM.cmd
```

1. SSH 입력란에 실제 Jetson의 `사용자명@IP`를 입력합니다.
2. 한국어 명령을 입력합니다 (예: 빨간색 블록을 A 구역으로 옮겨줘).
3. **Jetson에 계획 요청**을 선택합니다.
4. 대상 색상과 목적지 및 추가 공정을 확인합니다.
5. **계획 승인 및 실행**을 선택합니다.
6. 가상 장비의 선별, 집기, 배송, 내려놓기 및 복귀를 확인합니다.

준비된 계획만 표시하는 단계와 승인 후 실행을 구분합니다. Jetson의 `test.jpg`와 Windows 합성 장면은 색상으로 대응하며 실제 동일 물체의 위치 추적은 아닙니다. Windows와 Jetson의 로그를 별도로 보관합니다.

#### (6) 문제 해결

| 증상 | 확인 사항 |
| --- | --- |
| SSH 키 인증 실패 | Jetson IP/호스트 키, 등록된 공개키, `BatchMode=yes` 접속, SSH 계정 |
| JSON 대신 `cancelled / approval_required` 응답 | `process()`가 기본 계획 반환 모드인지 확인. 이전 Phase 4.3 버전은 로컬 승인을 시도했음 |
| 계획 형식 불일치 | `status`, `intent`, `requires_approval` 및 단계별 tool/arguments/step, 팀 `team_dispatch.py` 계약 |
| VLM 응답 없음 | Jetson 서버 health, 모델 경로, `test.jpg` 및 가상환경 경로 |
| 지원하지 않는 배송 또는 명령 | 팀 모드는 단일 블록 A/B 배송 및 색상 조회만 지원함 |

연결 또는 계획 요청 실패 시 기존 계획에 대한 자동 대체 실행을 전제로 하지 않습니다. 강제 SSH 장애 및 이전 계획 재사용 방지의 상세 테스트는 후속 검증 항목입니다. 실제 장비 서버에서는 Mock 실행 스크립트를 사용하지 않습니다.


## 8. 지원 명령 및 결과 예시

| Intent | 명령 예시 | 처리 결과 |
| --- | --- | --- |
| `query` | 가장 왼쪽 블록 색깔이 뭐야? | 시각 정보 응답 (공간 인식 오류 가능) |
| `pick` | 빨간색 블록을 집어줘 | 승인 후 Mock 집기 |
| `deliver` | 파란색 블록을 A 구역으로 옮겨줘 | 승인 후 Mock 집기 → 이동 → 내려놓기 |
| `move` | B 구역으로 이동해 | 상태 및 모드에 따른 Mock 이동, 이미지 추론 생략 |
| `return_home` | 원래 위치로 돌아가 | 상태 및 모드에 따른 Mock HOME 복귀 |
| `unknown` | 오늘 날씨 어때? | 작업 거부 |

위 표는 로컬 Mock 모드의 지원 범위입니다. 지원 색상은 red, blue, yellow, green이며 로컬 목적지는 A, B, P1, HOME입니다. 팀 통합 모드는 단일 블록의 A/B 배송 및 색상 조회로 제한되며 단독 pick, move, return_home과 P1/HOME 배송은 팀 Dispatcher에서 거부합니다. 목적지 ID는 실제 로봇 맵 좌표와 연결되어 있지 않습니다.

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

로컬 모드에서는 Tool 이름을 `RobotTools`의 Mock 함수에 매핑합니다. 실제 수동 승인 여부는 Local Approval Policy에서 결정하며, 승인 후 Dispatcher가 순차 실행하고 RobotState를 기록합니다. 팀 통합 모드에서는 `requires_approval: true`인 배송 계획을 반환하고 Windows가 최종 승인 및 실행을 담당합니다. Jetson의 로컬 상태는 팀 공정의 실제 상태로 사용하지 않습니다.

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

### 8.5. 팀 통합 계획 계약

명령: `빨간색 블록을 A 구역으로 옮겨줘`

실제 Jetson 원격 응답 (2026-12-18):

```json
{
  "status": "ready",
  "intent": "deliver",
  "requires_approval": true,
  "steps": [
    {"tool": "pick_object", "arguments": {"color": "red"}, "step": 1},
    {"tool": "navigate", "arguments": {"destination": "A"}, "step": 2},
    {"tool": "place_object", "arguments": {}, "step": 3}
  ]
}
```

팀원 Dispatcher는 허용된 계획을 다음과 같은 단일 공정 형식으로 변환합니다 (steps 예시).

```json
{
  "steps": [
    {"skill": "select", "target": "red", "destination": "A"}
  ]
}
```

팀원 시스템은 집기 전 색상 선별과 놓기 후 복귀를 모의 계획에 추가합니다. 조회 명령의 경우 `intent=query`, `requires_approval=false`, `answer.color`, 빈 `steps`를 사용하고 장비 작업은 실행하지 않습니다. 거부된 계획은 실행 가능한 계획으로 변환하지 않습니다.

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

### 9.4. Phase 4.4 팀 소프트웨어 통합 검증 (2026-12-18)

| 항목 | 결과 |
| --- | --- |
| 기존 TCP Mock 공정 `demo_fsm.py` | Basic / Advanced 모두 COMPLETE |
| 팀 Dispatcher 및 Drive Link 단위 테스트 | 8/8 통과 (8.757s) |
| Windows UI 예시 계획 실행 | 정상 동작 확인 (사용자 보고) |
| SSH 키 인증 및 비대화형 Python 호출 | 성공 |
| 실제 Jetson VLM 계획 JSON 반환 | 정상 (red → A, 3단계, requires_approval=true) |
| 계획 변환 및 Windows 승인 기반 모의 배송 | 정상 동작 확인 (사용자 보고) |
| 대표 한국어 명령 및 미지원 색상 차단 | 일부 시나리오 성공 및 거부 확인 (사용자 보고) |
| Phase 4.3 회귀 테스트 | 완료 (사용자 보고, 세부 최종 로그 미확보) |
| 강제 SSH/VLM 장애 및 이전 계획 재사용 방지 | 상세 시험 미수행 |
| 실제 카메라 기반 집기 및 물리 장비 제어 | 미검증 |

팀원 단위 테스트는 delivery, invalid_json, query, reject, step_contract, transport, no_spurious_arrival, tcp_stop_resume_and_cancel을 포함합니다. 실제 Jetson 원격 계획 호출과 구분하여 기록합니다. 정상·예외 명령 후보 20건 전체를 실행한 것이 아니므로 전체 성공률은 산출하지 않습니다.

#### 통합 트러블슈팅

최초 원격 호출은 SSH 연결 자체에는 성공했으나 다음 응답을 반환했습니다.

```json
{
  "status": "cancelled",
  "authorization": "none",
  "results": [],
  "reason": "approval_required"
}
```

원인은 Phase 4.3에서 `RobotAgent.process()`가 로컬 승인과 Tool 실행까지 수행하도록 변경된 반면, 팀원 어댑터는 해당 메서드가 실행 계획을 반환할 것으로 기대했기 때문입니다. 비대화형 SSH 요청에서 로컬 승인이 성립하지 않아 작업이 차단되었습니다.

해결 방법은 `agent_main.py`의 기본 호출을 `process(command, execute=False)`로 변경하고 계획 검증 후 즉시 반환하도록 분리한 것입니다. 기존 CLI에서는 `execute=True`를 전달하여 승인 정책, Mock Tool, 상태 관리 기능을 유지했습니다. 팀원 서버, 클라이언트, FSM 및 Dispatcher 코드는 수정하지 않았습니다.

수정 후 실제 Jetson의 `ready` 계획 JSON 반환과 팀원 모의 공정 연동 성공을 확인했습니다. 이는 통신 및 소프트웨어 인터페이스 검증 결과이며, 모델의 일반화 정확도나 실제 로봇 제어 안전성을 의미하지 않습니다.

## 10. 제한 사항 및 후속 개발

- 현재 `test.jpg`를 사용하는 고정 이미지 기반 테스트입니다.
- VLM이 좌우 위치나 순서(왼쪽에서 두 번째 등)를 잘못 판단할 수 있습니다. 향후 OpenCV/YOLO 중심 좌표 기반 공간 연산 Tool로 보완할 예정입니다.
- 색상 추출은 제한된 어휘의 정규표현식 매칭이며 부정문, 복합 명령 및 임의 물체에는 한계가 있습니다.
- 로봇 위치와 물체 보유 상태는 메모리상의 Mock 상태이며 재실행하면 HOME / null로 초기화됩니다. 실제 집기 좌표, 센서 피드백 및 작업 성공 여부와는 연결되지 않았습니다.
- 고정 이미지에는 Mock 집기·배송 결과가 반영되지 않습니다. 단독 내려놓기 자연어 Intent와 자동 복구는 아직 미구현입니다.
- 로컬 승인 기능은 CLI 기반이고 팀 통합 모드에서는 Windows 승인 UI를 사용합니다. VLM 연동 모드에서 다중 물체 처리 및 Multi-turn 문맥 보완은 미구현입니다.
- 승인 정책 및 상태 사전 검사는 실제 충돌 방지, 비상 정지, 경로 안전성 검증을 대체하지 않습니다. Conditional 자동 이동은 현재 Mock 환경 전용입니다.
- 팀원 TCP/JSON Mock 통신 및 SSH 기반 원격 계획 수신은 통합 검증했습니다. 실시간 장비 상태 동기화, 실제 카메라의 좌표 보정, 강제 연결 실패/타임아웃 및 재시도 검증, ROS2/실물 연동은 후속 작업입니다.
- 팀 통합은 단일 블록 A/B 배송 및 색상 조회를 대상으로 합니다. Jetson의 로컬 RobotState와 팀 FSM 상태는 별도로 관리되며 실제 장비 상태의 단일 기준은 팀 통신·제어 시스템에서 확정해야 합니다.

| Phase | 내용 | 상태 |
| --- | --- | --- |
| 1 | PC VLM 추론 베이스라인 | 완료 |
| 2 | Zero-shot 벤치마크 및 모델 후보 선정 | 완료 |
| 3 | Jetson BF16/GGUF 배포 및 성능 비교 | 완료 |
| 4.1 | 로컬 llama-server API 검증 | 완료 |
| 4.2 | Intent Parser, Vision, Validation, Planner 통합 | 기초 구현 완료 |
| 4.3 | 로컬 Mock Tool, Dispatcher, RobotState, 사용자 승인 및 상황별 승인 정책 | 완료 |
| 4.4 | 기존 팀원 TCP/JSON Mock/FSM과 SSH/JSON 계획 연동 및 대표 시나리오 검증 | 기본 통합 완료 |
| 이후 | 실제 카메라, 실제 장비 상태 및 TCP/ROS2/SO-101 로봇 제어 통합, 장애/안전 검증 | 예정 |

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
id_ed25519*
id_rsa*
*.bak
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
- [factory_oh 팀 통합 저장소](https://github.com/quesi-human/factory_oh)
- [TEAM_VLM.md (팀 VLM 통합)](https://github.com/quesi-human/factory_oh/blob/main/status_hub/TEAM_VLM.md)
- [PROTOCOL.md (장비 통신 규약)](https://github.com/quesi-human/factory_oh/blob/main/status_hub/PROTOCOL.md)

본 문서는 2026-12-16 Jetson 환경 구축 기록, 2026-12-17 엣지 배포 비교 보고서, Phase 4.2/4.3 실행 로그 및 2026-12-18 Phase 4.4 통합 실행 로그와 사용자 성공 보고를 기반으로 갱신했습니다. 설치 절차는 기존 검증 기록을 유지했으며 새 장치에서 전체 재현을 수행한 것은 아닙니다.
