# New show lines for free (ChatGPT or Gemini on the web)

GoldCandle's goblins talk from a bank of about 5,400 lines (`studio3d/line_bank.py`), built from short parts. To grow it,
nothing needs installing and no AI runs during the nightly show: an AI chat writes new parts, a checker keeps only the safe
ones, and a pull request adds them.

## Kevin's part (about one minute)
1. Open a ready prompt from Kevin's project files, folder `goldcandle-scripts-2026-12-22/prompts/`, for example
   `react_b.up_big.txt` (Grix's remark after a big price jump).
2. Copy all of it into ChatGPT or Gemini on the web and send it.
3. Paste the AI's answer into the Claude Duet chat, saying which prompt it was for.

Claude does the rest: runs the checker, saves what passes, opens a pull request with samples, and merges on your yes.

## What the checker refuses
Any number or number word, money, buy or sell (only Grix's verdict table advises), a cause or a prediction, Blizzard
character names, famous game quotes, places from later expansions (WoW: Forever is set before The Burning Crusade), names
it doesn't know, a word said twice in one line, and parts that make too many lines that break those rules. A kept part is
joined with its partner parts, so one good reaction makes a handful of new lines.

## Commands (for Claude or anyone in the repository)
```
python3 studio3d/script_ai.py parts                                        # every part list and its size
python3 studio3d/script_ai.py brief --part react_b.up_big --n 30           # the prompt to paste
python3 studio3d/script_ai.py vet --part react_b.up_big --file reply.txt --save   # keep what passes
python3 studio3d/test_line_bank.py                                         # every kept part is checked again
```
Kept parts live in `studio3d/line_parts_extra.json`. `ollama` and `gemini` providers exist in `script_ai.py propose`
for a later, hands-off setup; both need Kevin's yes (an install on his PC, or a new key).
