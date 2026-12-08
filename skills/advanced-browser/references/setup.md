# Setup

Read this to install the extension, register the native host and connect an agent. Needs Node 18 or later, and Chrome (or another Chromium browser) on macOS or Linux. Windows needs one manual step, noted at the end.

## 1. Use a separate Chrome profile first

Create a new profile (Chrome menu, Profiles, Add) or start Chrome with its own data folder. Sign in to the sites you want the agent to use in that profile only. A separate profile limits what a mistake can reach. Move to your main profile later if you want, once you trust the setup.

## 2. Load the extension

1. Open `chrome://extensions` and switch on Developer mode.
2. Choose Load unpacked and select this skill's `extension/` folder.
3. Copy the 32-letter extension ID shown on its card. You need it in the next step.

Chrome shows a warning bar ("started debugging this browser") while the agent controls a tab. Do not hide it: it is how you can see control is active, and cancelling it stops the agent.

## 3. Register the native messaging host

The host lets Chrome start the bridge process. Run from the skill folder (a dry run first shows what will be written):

```bash
node bridge/install-host.mjs --extension-id <your-extension-id>
node bridge/install-host.mjs --extension-id <your-extension-id> --write
```

Use `--browser chromium|edge|brave` for other browsers. The installer writes one manifest in the browser's `NativeMessagingHosts` folder and one wrapper script in `~/.advanced-browser/`. `--uninstall --write` removes the manifest. The manifest pins the extension ID, so no other extension can start the host.

## 4. Connect the agent

Register the MCP server with your agent. It speaks MCP over stdio. For Claude Code:

```bash
claude mcp add advanced-browser -- node <skill-folder>/bridge/server.mjs
```

For other agents, add a stdio server whose command is `node` and whose argument is the path to `bridge/server.mjs`. Start the agent, then ask it to call `browser_status`. It should report `connected: true` once Chrome is open with the extension enabled.

## 5. Grant a site

Open a tab on the site, click the extension icon, pick a level and choose Grant this tab's site. Levels: `read` (look), `interact` (click and type), `upload` (attach files), `evaluate` (run script). Leave Remember unticked to grant for this browser session only.

For uploads, also set the folder the agent may upload from, before starting the agent:

```bash
export ADVANCED_BROWSER_UPLOAD_DIR=<folder-for-uploads>
```

## Where things live

`~/.advanced-browser/` (override with `ADVANCED_BROWSER_HOME`) holds the socket, the token, `audit.log` and a `session/` folder for screenshots. The folder is mode 0700 and the files 0600.

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| `NOT_CONNECTED` | Chrome is closed, the extension is disabled, or the host is not registered. Check the extension ID in the manifest matches `chrome://extensions`. |
| Extension shows "Native host has exited" | The MCP server is not running. Start the agent so it starts `server.mjs`. |
| `DEBUGGER_DETACHED` | DevTools is open on that tab, or you cancelled the warning bar. Close DevTools and ask for the action again. |
| Works once, then stops after idle | Chrome stopped the service worker. The keep-alive alarm reconnects within a minute; ask again. |
| Remote debugging port does nothing | Chrome 136 and later ignore `--remote-debugging-port` on the default profile. This skill does not use it. |

## Windows

Registering a native host needs a registry key (`HKCU\Software\Google\Chrome\NativeMessagingHosts\com.advanced_browser.host`) pointing at the manifest, and the installer does not write it. The bridge uses a named pipe there. Treat Windows as untested.
