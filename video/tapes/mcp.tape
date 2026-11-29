# Spec 15.3, part 7: Claude Code connected to the Backcast MCP server lists the playbooks, explains one signal with
# its sources and runs a playbook. record_all.sh writes /tmp/backcast-demo/mcp.json. Claude runs in that folder, so
# no home path shows. Check the first frames: the Claude Code header must show no account e-mail.
Output "../public/rec/term-mcp.mp4"
Source "_settings.tape"
Source "_theme.tape"
Set FontSize 24
Hide
Type `cd /tmp/backcast-demo && PS1='\[\e[38;2;74;144;240m\]> \[\e[0m\]' && clear`
Enter
Sleep 1s
Show
Sleep 600ms
Type "claude --mcp-config mcp.json --strict-mcp-config --allowedTools mcp__backcast"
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
Sleep 45s
Type "Explain the strongest signal of the top playbook, with its sources."
Sleep 500ms
Enter
Sleep 60s
Type "Run that playbook for Finland as of today and show the predictions."
Sleep 500ms
Enter
Sleep 60s
Ctrl+C
Sleep 300ms
Ctrl+C
Sleep 1s
