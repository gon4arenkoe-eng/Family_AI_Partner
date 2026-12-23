# Manual acceptance
1. Close browser; native runtime still listens.
2. Say `Фима, привет`; response is neural TTS, not browser speechSynthesis.
3. Follow-up within 45 seconds works without wake word.
4. Speak while Fima talks; playback stops (barge-in).
5. Voice requests retain X-Actor-ID and input_mode=voice.
6. `Фима, открой Блокнот` must end-to-end execute through FamAI governance/device agent and be verified before device-action PASS.
