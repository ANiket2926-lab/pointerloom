# Models and voice

Try the sample file search first. To check a new model, stay in **Dry run**, choose **Sample screen** again after switching models, and ask “Where is the Search files box?” Review the endpoint in the run prompt. The image and request will go there.

## Local servers

| Selection | Default API base | What to supply |
| --- | --- | --- |
| Ollama | `http://localhost:11434/v1` | Exact name of an installed vision model |
| LM Studio | `http://localhost:1234/v1` | Model ID exposed by your running server |
| OpenAI compatible | `http://localhost:8000/v1` | Model with image support and streaming chat completions |
| Local Whisper | `http://127.0.0.1:8178/v1` | Local server providing `/audio/transcriptions` |

No server or model weights are bundled. The model name shown by default is an editable example. To change the compatible API base for this process, set `POINTERLOOM_OPENAI_COMPATIBLE_BASE_URL` before launching. Use a trusted HTTPS endpoint or a loopback address. Local Whisper only accepts loopback addresses.

## Hosted services

Paste the provider key into **Set up**, or supply the provider's standard environment variable before launch. The desktop also reads `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, and `OPENROUTER_API_KEY`. Avoid pasting secrets into task text or saving them in the repository. A transcription service can be different from the planning service. Review both independently.

## Troubleshooting

- **No screen** · Choose **Image…** to test a still image. On Wayland, use the portal if your desktop offers it. Switch to an X11 login for Drive.
- **No microphone** · Check the input device, OS microphone permissions and PortAudio installation. You can still type a task.
- **Wrong characters** · X11 typing uses the first keyboard layout, including its Shift layer. Unsupported text is rejected before entry.
- **Drive declined** · Confirm that a real display is selected, the target has focus, and the input monitor can start. A focused window changing during approval cancels the action. On Windows, use a normal application at the same privilege level.
