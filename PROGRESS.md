# Development Progress

## Episode 001 - Repository Initialization

Date: 2026-12-21
Status: Completed

### Verified

- Local Git repository initialized.
- Private GitHub repository created.
- main and dev branches synchronized.
- Active development branch: dev.
- Initial verified commit: e301354.
- Working tree verified clean after initialization.

### Environment

- Development platform: macOS.
- Conda available.
- Hardware and compute capabilities not yet inspected.
- Project-specific environment not yet created.

### Pending

- Hardware inspection.
- MVP scope finalization.
- VLM selection.
- Versioned environment setup.
- First zero-shot inference.

### Next Step

Inspect hardware, Python and available compute backends.

### Resume on Another Machine

git clone -b dev https://github.com/shubha07m/vlm-time-machine.git
cd vlm-time-machine

GitHub authentication is required.

## Episode 002 - Documentation and Hardware Inspection

Date: 2026-12-21
Status: Completed

### Verified

- Project rules and initial documentation committed.
- Verified documentation commit: ee2676a.
- dev synchronized with origin/dev.
- main remains at e301354.
- Working tree verified clean.

### Hardware

- Platform: macOS 26.6.2, Darwin arm64.
- Processor: Apple M4 Max.
- Unified memory: 64 GiB.
- Available disk: 29 GiB.
- Base Python: 3.12.9.
- Conda: 25.1.1.

### Constraints

- Disk utilization is 97%.
- MPS runtime capability not yet tested.
- No project-specific environment or model installed.

### Decisions

- Continue development on dev.
- Retain Conda for environment management.
- Survey VLM candidates before installing dependencies.
- Engage Codex after establishing the initial working
  foundation and clearer repository requirements.
- Avoid premature repository expansion.

### Next Step

Inspect disk usage and existing model caches.
Finalize MVP scope and select a usable zero-shot VLM.

## Episode 003 - Cache Inspection and Portability

Date: 2026-12-21
Status: Completed

### Verified

- Previous progress commit: 63c1cff.
- dev synchronized with origin/dev.
- Working tree clean before this episode.
- Hugging Face cache: 57 GB.
- Ollama model storage: 164 GB.
- Conda package cache: 23 GB.
- PyTorch cache: 392 MB.
- Ollama available on current machine.

### Decisions

- Existing installations are optional optimizations,
  not project prerequisites.
- Fresh installation must work without existing models
  or project-specific environments.
- Target portability includes Apple Silicon, CPU
  and Linux/CUDA systems.
- Model selection must prioritize quality, usability,
  trainability and portability over cache availability.
- No model downloads or dependency installations yet.

### Next Step

- Finalize the initial product workflow.
- Survey current zero-shot VLM candidates.
- Select model and inference framework.
- Establish a versioned project environment.

## Episode 004 - Model Selection and Rationale

Date: 2026-12-21
Status: Decision finalized; implementation pending.

### Model Choice

- Primary: Qwen/Qwen3-VL-4B-Instruct.
- Lightweight fallback: Qwen3-VL-2B-Instruct.
- Future quality comparison: Qwen3-VL-8B-Instruct.
- Inference: Hugging Face Transformers + PyTorch.
- Initial post-training: Multimodal SFT with PEFT LoRA.

### Why Qwen3-VL-4B

- Balances visual reasoning quality, compute requirements
  and practical post-training support.
- Native multi-image and video understanding supports
  temporal comparison and future video inputs.
- The 2B/4B/8B family allows substantial code reuse
  across different hardware configurations.
- Established training ecosystem reduces implementation
  effort and supports future preference optimization.

### Why VLM Instead of Video Generation

- Task alignment: Understand and explain real visual
  changes rather than synthesize new frames.
- Grounding: Identify what remains, what changed and
  what is uncertain using observed visual evidence.
- Training alignment: Human-corrected textual responses
  naturally support multimodal SFT and DPO datasets.
- Frugality: Avoid unnecessary generation infrastructure
  and computational overhead during initial development.
- Future extension: Video generation may serve as an
  optional visualization layer, not the reasoning engine.
  Generated transitions must be labeled as synthetic,
  never presented as observed historical evidence.

### Trade-offs and Verification

- Defer multi-model benchmarking and video generation
  until the initial reasoning product is functional.
- Model selection is based on capability and ecosystem
  suitability, not an independently measured winner.
- Local latency, memory, MPS compatibility and temporal
  reasoning accuracy remain unverified.

### Documentation Policy

- Update documentation after meaningful decisions or
  completed development phases, not every minor change.
- Record concise reasons, trade-offs and verification
  status for important engineering decisions.

### Next Step

Verify official model requirements, establish the
portable environment and execute zero-shot inference.
