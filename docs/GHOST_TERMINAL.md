# GHOST Terminal browser app

The homepage overlay is a browser-native port inspired by `ghost_terminal_v2.py`. Opening it starts the local JavaScript UI loop, animated canvases, progress state, and an interactive command prompt in the same page; it does not need a backend connection.

The original Python file creates a Tkinter desktop window, which a regular browser cannot host. The browser port does not execute that file, Python snippets, a shell, PTY, compiler, or host actions. Its command prompt accepts only `help`, `status`, `clear`, `restart`, `panel 0` through `panel 9`, `dismiss`, `sound`, and `exit`; other input is rejected. No target addresses, credentials, or arbitrary commands are accepted or executed. The native Tkinter launcher remains separate.

## Browser session controls

- Enter `help` in the prompt to list the built-in commands.
- Press `Escape`, use the close button, or navigate back to close the overlay and stop its animation timers.
- Browser back closes the overlay in the current tab; closing it with Escape or the close button restores focus to its trigger.

## Local use

Serve the site over HTTP as described in the [README](../README.md#run-locally-windows--powershell), open the homepage, and select the terminal-inspired UI trigger. The browser app works without the API; unrelated website forms still need the API.