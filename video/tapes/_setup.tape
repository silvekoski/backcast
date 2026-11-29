# Hidden start of every take: the repo (or its sandbox copy), its venv on PATH, true colour for rich, the prompt in the kit accent.
# No LLM key in the take: every model answer must come from the cache, so a take can never spend budget.
Hide
Type `cd "$BACKCAST_REPO" && export PATH="$PWD/.venv/bin:$PATH" PYTHONPATH="$PWD/engine" COLORTERM=truecolor PS1='\[\e[38;2;74;144;240m\]> \[\e[0m\]' && unset OPENROUTER_API_KEY && clear`
Enter
Sleep 1s
Show
