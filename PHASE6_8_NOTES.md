# Phase 6.8 — Native Agent / Realtime Voice / Full Computer Control

## Intent
Phase 6.8 replaces the Phase 6.7 prototype UX with a product-like FamAI experience and expands Device Agent from scoped file access to an explicit, owner-granted full-control mode.

## Full computer control
Set `FAMAI_DEVICE_CONTROL_MODE=full` only on a device whose owner has intentionally granted FamAI full control. The agent then exposes filesystem, PowerShell/zsh, app launch, browser, screenshot, mouse, keyboard and clipboard capabilities under the OS account running the agent. The token remains mandatory and every device action is written to `~/.famai/device-audit.jsonl`.

OS security is not bypassed. On macOS, Accessibility and Screen Recording permissions must be granted by the Mac owner. On Windows, the Device Agent has the privileges of the Windows account that started it.

## Voice
The web client adds a continuous wake-word conversation loop while the FamAI page is open. Wake word variants include `FamAI / фамай / фэмай`. After activation there is a 45-second conversational window. Speech output is normalized before TTS so Markdown, links, bullets and formatting punctuation are not read literally.

The browser voice path is a realtime interaction layer, not yet a background OS microphone daemon. True background always-on voice when no FamAI window is open requires a later native audio companion and OS microphone permissions.

## Governance boundary
Full capability does not mean self-expanding authority. The device owner grants full mode outside the LLM. Device token authentication, actor propagation, confirmation for state-changing UI operations, and audit remain separate from model reasoning.
