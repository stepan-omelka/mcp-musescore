# Troubleshooting

[Overview](../README.md) · [Setup](setup.md) · [Tools](tools.md) · [Repeats & drum charts](drum-charts.md) · [Skills](skills.md) · [Development](development.md) · [Troubleshooting](troubleshooting.md)


## Connection Issues
- **"Not connected to MuseScore"** (the plugin's server can't be reached):
  - Ensure MuseScore is running with a score open
  - Run the MuseScore plugin (Plugins → MuseScore API Server)
  - Check that port 8765 isn't blocked by firewall
- **"MuseScore did not answer within 60 s"**: the plugin received the command but sent no reply. MuseScore is usually showing a dialog (a save prompt, an import report) or is still busy; close the dialog and try again. For commands that really take longer, raise the limit with the environment variable `MUSESCORE_TIMEOUT` (in seconds) in the server's configuration
- **"The connection to MuseScore was lost after sending …"**: the command reached MuseScore, but its reply did not come back, so it may or may not have been applied. It is not sent again automatically, to avoid applying it twice: check the score (or `get_score`) before repeating it

## Plugin Issues
- **Plugin not appearing**: Check the `.qml` file is in the correct plugins directory (on Ubuntu with Snap or Flatpak, see [Ubuntu](setup.md#ubuntu))
- **Plugin listed as "musescore-mcp-websocket"**: you have an older copy of the plugin without its `title`; update the `.qml` file and restart MuseScore
- **Plugin won't enable**: Restart MuseScore after placing the plugin file
- **No console output**: Run MuseScore from terminal to see debug messages
- **New plugin actions are "Unknown command"**: MuseScore is still running the old plugin. Restart MuseScore and run the plugin again
- **`go_to_measure` reports "Measure: 1" and the next note or time signature lands in bar 1**: an older plugin selected the bar inside an undo command, where the new selection isn't readable yet, so the cursor stayed where it was. Update the `.qml` file and restart the plugin. With an old copy, `go_to_beginning_of_score` followed by `next_element` steps reach the bar instead

## Python Server Issues
- **"No server object found"**: The server object must be named `mcp`, `server`, or `app` at module level
- **WebSocket errors**: Make sure MuseScore plugin is running before starting Python server
- **Connection timeout**: The MuseScore plugin must be actively running, not just enabled
- **Claude doesn't see new tools, or reading a large score fails with "message too big"**: Claude Desktop is still running an old server process. Quit it completely and start it again, then open a new chat

## Score Files and Highlights
- **"Could not find the saved file of the score open in MuseScore"**: save the score once in MuseScore (a new score has no file yet), or pass `score_path`
- **"… is not the file of the score open in MuseScore"** or **"… has N staves and M measures, but the open score has …"**: the file edit was refused to protect the other file; nothing was changed. Save the open score and try again without `score_path`
- **Working in a part's tab** (e.g. the drum part of a full score): file edits first save that part as its own score, `<score> - <part>.mscz`, and open it in place of the full score, whose file is backed up and left unchanged
- **Opening another score while the plugin runs**: MuseScore 4 opens it in a new window, which the plugin can't reach; the plugin keeps working on the score in its own window. Tools that switch scores (`make_part_score`, the file edits) close the current score first and verify the switch
- **Undoing measure-repeat signs**: the score was reloaded, so Ctrl+Z does not reach back; use `restore_backup`
- **Highlight boxes no longer line up**: the layout changed after they were drawn; run `clear_highlights` and highlight again

## Skills
- **Upload rejected**: the ZIP must contain the folder (`musescore-drum-chart/SKILL.md`), not the files at its root, and the folder name must match the `name:` in `SKILL.md`. Package it with the command in [Installing a skill](skills.md#installing-a-skill-in-claude-desktop-or-claudeai)
- **Claude doesn't use the skill**: check it is switched on under Customize → Skills and that code execution is enabled in Settings → Capabilities; mention "drum chart" in your request
- **Claude follows old instructions**: upload the skill again after changing it

## API Limitations
- **Selection persistence**: Some operations may affect current selection
- **Measure-repeat signs**: not available to plugins, hence the [file edit](drum-charts.md#how-measure-repeat-signs-are-applied)
- **Voltas**: no dedicated plugin API; `add_volta` is experimental

## Security
- **Commands need a password.** MuseScore's plugin API (`api.websocketserver.listen`) binds `QHostAddress::Any` and offers no way to restrict it, so the plugin's server on port 8765 can be reached from other computers on your network. To keep them out, every command carries a password, and the plugin refuses commands without the right one. You never type it: the MCP server makes a random one (32 bytes) on first use and keeps it in `~/.musescore-mcp/token`, readable only by your user account, and the plugin reads the same file. To change it, delete the file and restart the MCP server.
- **What the password doesn't cover:** a program running as your user can read the file, and the traffic is not encrypted, so someone who can watch your network traffic could copy it. On an untrusted network, also block incoming connections to port 8765 in your firewall (macOS: System Settings → Network → Firewall), or stop the plugin when you're done.

### "MuseScore's plugin refused the command"
The plugin did not get the right password. Usually the copy of `musescore-mcp-websocket.qml` in MuseScore's Plugins folder is older than the server: copy it there again, then quit and reopen MuseScore (it keeps the old plugin in memory until it restarts; Claude can do this with `restart_musescore`) and choose **Plugins → MuseScore API Server** again. If that doesn't help, delete `~/.musescore-mcp/token` and restart the MCP server; it makes a new password, which the plugin picks up by itself.
