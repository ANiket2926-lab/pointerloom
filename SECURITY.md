# Privacy and safety

## Before a run

- Try the offline sample first. Use a disposable editor for live input. Keep private messages, passwords and customer data off the selected display.
- Check the endpoint before every model or voice request. A hosted provider receives your request and screenshot, including other windows on that display. Drive can send additional frames. Cloud transcription sends recorded audio to the speech provider. These are separate choices.
- Demo and Quick commands process text locally. Voice settings still apply if you record audio. A server on your machine can forward requests elsewhere. Check the server's configuration.
- Keys entered through the interface and the activity history are kept in process memory. Close the app to forget entered keys. Environment variables, portal screenshots, crash dumps and provider records can persist separately.

## During Drive

Drive sends real keyboard and pointer events. The active window receives keystrokes even if it is on another monitor. Stay present, use a standard user session and check all prompts. The app attempts to interrupt the run on manual input and checks focus after a confirmation. Press **Escape twice** to stop an active run. A stop cannot undo actions already taken.

Models can misread a screen or follow instructions embedded in a page. Confirmation checks cannot catch every unsafe action. Avoid using Drive for payments, credentials, destructive operations or sensitive accounts.

## Report a security issue

Use **Security → Report a vulnerability** on GitHub if available. Otherwise open a public issue asking the maintainer for a private contact channel. Leave out exploit details, secrets, recordings and private data. Share a minimal, sanitized example privately once a channel is available.
