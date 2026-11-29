# Check take for the theme and the font, not for the video: the ASCII logo and the status colours.
Output "../public/rec/_check.mp4"
Source "_settings.tape"
Source "_theme.tape"
Source "_setup.tape"
Type "cat brand/backcast-logo.txt"
Enter
Wait
Type `printf '\e[34mblue \e[1;94mbold accent\e[0m \e[33mwarn \e[31mbad \e[32mgood \e[2mdim\e[0m\n'`
Enter
Wait
Sleep 1s
Screenshot "../public/rec/_check.png"
