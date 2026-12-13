# Venice-inspired interface

The chat page is a standalone dark interface with a compact sidebar, session history, centered welcome state, message stream and composer.

The Intelligence Lab is a separate page. It reads model readiness, teacher metadata and cycle history from the NEXUS API. It displays only backend-reported values and does not invent training progress.

The chat uses the dedicated NEXUS chat-completions endpoint. The model must be explicitly loaded before inference. The API key and backend URL are kept in session storage for the current browser session.
