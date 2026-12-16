# Origin and attribution

Pointerloom is an independent desktop application derived from [Freefall](https://github.com/walidboulanouar/freefall). The desktop port began with the Freefall 0.2.0 source archive identified by the ZIP comment `736c8378bb37fabd003f4554ce3ec6a4c71f6af8`.

## Code we adapted

Freefall contributors wrote the underlying planning loop, command language, model adapters, safety checks, screen and input utilities, and much of the test suite. Their original copyright and MIT permission notice are preserved in [LICENSE](https://github.com/ANiket2926-lab/pointerloom/blob/main/LICENSE). Freefall's [Windows notes](https://github.com/walidboulanouar/freefall/blob/main/clients/MONOREPO.md) also credit the [Voice-control-agent Windows port](https://github.com/aievolutionpl/Voice-control-agent) for key and pointer mapping. Its [MIT notice](https://github.com/aievolutionpl/Voice-control-agent/blob/main/LICENSE) matches the included notice.

## What changed

We studied the source and adapted it for a standalone Python desktop application. The port adds a shared Tk interface, a sample file search, session and confirmation handling, X11 input and interruption support, a Linux screenshot portal, and portable build tools. It uses foreground input. The original project's native clients, release feeds, logos, and marketing assets are outside this distribution.

## Project names

Freefall describes itself as an alternative to OpenAI's Skydive. Its documentation says the authors used Skydive during development. This port was based on the published Freefall source. No Skydive source, binaries, or brand assets were used to make this port.

Pointerloom is independent of OpenAI and the upstream projects. Their names identify the projects and compatible services. No endorsement is implied.

## Distribution

The Pointerloom changes are offered under the same [MIT license](https://github.com/ANiket2926-lab/pointerloom/blob/main/LICENSE). Retain the copyright and permission notice when redistributing the software or substantial portions of it. Third-party runtimes, libraries, model weights and services have separate licenses or terms. Model weights and service credentials are not included.
