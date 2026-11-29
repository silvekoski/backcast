# Spec 15.3, part 7: Claude Code connected to the Backcast MCP server lists the playbooks, explains one signal with
# its sources and runs a playbook. record_all.sh writes /tmp/backcast-demo/mcp.json. Claude runs in that folder, so
# no home path shows. --setting-sources project keeps the user's own status line and hooks out of the take, and
# --verbose shows each tool call with its input and result. Check the frames: no account e-mail, key or token.
Output "../public/rec/term-mcp.mp4"
Source "_settings.tape"
Source "_theme.tape"
Set FontSize 24
Hide
Type `cd /tmp/backcast-demo && unset $(env | grep -o '^CLAUDE[A-Z_]*') && PS1='\[\e[38;2;74;144;240m\]> \[\e[0m\]' && clear`
Enter
Sleep 1s
Show
Sleep 600ms
Type `claude --mcp-config mcp.json --strict-mcp-config --tools "" --allowedTools mcp__backcast --setting-sources project --effort low --verbose`
Sleep 500ms
Enter
# The folder trust question (first run only). Its default is "No, exit", so Down selects "Yes, I trust this folder".
# On a later run the folder is trusted: Down and Enter on an empty prompt do nothing.
Hide
Sleep 8s
Down
Sleep 300ms
Enter
Sleep 3s
Show
Sleep 1s
Type "List the live Backcast playbooks with their backtest numbers."
Sleep 500ms
Enter
Sleep 60s
Type "Explain signal constr-1718f94f58dc4215 with its sources."
Sleep 500ms
Enter
Sleep 70s
Type "Run playbook pb-aging-instrument-fleet-replacement for Finland and show the top predictions."
Sleep 500ms
Enter
Sleep 80s
Ctrl+C
Sleep 300ms
Ctrl+C
Sleep 1s
