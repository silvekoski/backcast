# Spec 15.3, part 3: the backtest results table of the published run (bt-20261129-050905 in backtest.json).
# --report reads backtest.json and runs nothing: a full run takes more than 15 minutes and rewrites the report files.
Output "../public/rec/term-backtest.mp4"
Source "_settings.tape"
Source "_theme.tape"
Source "_setup.tape"
Sleep 600ms
Type "backcast backtest --report"
Sleep 500ms
Enter
Wait
Sleep 4s
