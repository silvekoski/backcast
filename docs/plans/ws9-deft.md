# Deft Rewrite steps (agent-browser)

Checked on 2026-11-29 by ws9.

## Status

- No agent-browser profile on this machine has a Deft sign-in. `agent-browser profiles` finds no Chrome user data folder. No saved state file exists.
- Deft without a sign-in: the console accepts the text, but the Rewrite button shows the alert "Create an account to keep using Deft. Free accounts include three requests per day." The Draft panel stays empty.
- Result: the test rewrite did not run. `submission/copy/_deft-test.deft.md` does not exist. See `docs/decisions/ws9.md`.

## What the page looks like

- URL: `https://deftwriting.com/console`. The home page form also sends you there.
- Left panel, top: a "Writing mode" group with two buttons, "Rewrite" and "Generate". Rewrite is the default.
- Under it: the "Agent Mode" checkbox. It is on by default. It costs 3 credits on paid plans and can take 1 to 20 minutes more.
- Input: the textarea with the label "Improve the style of an AI-generated text". Its `maxLength` is 600000 characters, so length is not a limit for our texts.
- Submit: the dark "Rewrite" button at the bottom of the left panel. This is the second "Rewrite" button on the page.
- Output: the textbox "Draft" in the middle panel.
- Right panel: "Copy to clipboard", "Download PDF", "Share public link", "Analyze metrics". They are disabled until a result exists.
- Limit: a free account has 3 requests per day (pricing page). Put more than one text in one request when you are on the free plan.

## Commands

Run these after a person signs in once in a persistent profile. Use the same `--profile` path each time.

```bash
S="agent-browser --session deft --profile $HOME/.agent-browser/profiles/backcast"
$S open https://deftwriting.com/console
$S wait --load networkidle
$S snapshot -i -c
```

Check the sign-in in the snapshot. If you see `button "Sign in"` in the header, or `button "Sign Up"` under the textarea, there is no sign-in. Stop and record it.

Then, with the refs from the snapshot:

```bash
# 1. Choose the Rewrite mode: the first "Rewrite" button, inside the "Writing mode" group.
$S click @<ref of the Rewrite mode button>

# 2. Paste only the "## Text" part of the draft. fill sets the React value correctly (checked on 2026-11-29).
TEXT=$(awk '/^## /{f=($0=="## Text")} f && !/^## /' submission/copy/NAME.draft.md)
$S fill @<ref of the textbox "Improve the style of an AI-generated text"> "$TEXT"
$S get value @<same ref>     # read it back and compare with the draft

# 3. Send it: the second "Rewrite" button, at the bottom of the left panel.
$S click @<ref of the submit Rewrite button>

# 4. Wait for the result. Agent Mode can take up to 20 minutes, so poll.
for i in $(seq 1 120); do
  out=$(echo 'const t=[...document.querySelectorAll("textarea,[contenteditable=true],[role=textbox]")].find(e=>(e.getAttribute("aria-label")||"")==="Draft");t?(t.value??t.innerText):""' | $S eval --stdin)
  [ ${#out} -gt 10 ] && break
  $S wait 10000
done

# 5. Save the result.
$S snapshot -i -c                   # find the ref of textbox "Draft"
$S get value @<ref of Draft> > submission/copy/NAME.deft.md   # use get text if get value is empty
$S close
```

For the free plan, join texts into one request with a marker line between them, for example `=== tagline ===`. Split the result on the markers. Check that Deft kept the markers.

## Checks after each rewrite (spec 0.7, step 4)

- Every number, name, date and claim is the same as in the draft. Every `{{placeholder}}` is still there, unchanged.
- The character limit holds: title 80, tagline 140, description 5000.
- No em dashes. Nothing new is claimed.
- If a check fails, fix the Deft version by hand in its style, and write the fix at the end of the same file.
