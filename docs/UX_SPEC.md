# Kairos Alerts: Bot front-end (menu, buttons, commands, help)
 
How the bot looks and feels in Telegram, and which file owns each piece.
Code for the files below already exists and is tested (35 tests, no network needed). This document explains it and gives the OpenSpec change (03b) plus the sentences to add to later changes.
 
## 1. Design principles
 
1. **Two kinds of buttons, two jobs.**
   - *Reply keyboard* (bottom of the screen, always there): navigation. Tapping a button sends its label as an ordinary text message.
   - *Inline buttons* (under one message): actions on that thing, like Untrack on one wallet. Tapping sends hidden *callback data*, not a message.
2. **Every action has a command and a button.** Power users type `/list`, others tap `📋 My wallets`. Both run the same function.
3. **Say what to do next.** Every reply and every error ends with the way forward (a button, a command, or `/cancel`).
4. **All words in one file** (`texts.py`), so wording changes never touch logic.
5. **Never leave the user in silence.** Unknown text, old buttons and abandoned conversations all get an answer.
 
## 2. Menu map
 
```
Bottom keyboard (always visible)
├─ ➕ Track wallet    -> asks for "0xADDRESS label"            (/track)
├─ 📋 My wallets      -> one card per wallet                   (/list)
│                         └─ [📊 Positions] [🗑 Untrack] -> [✅ Yes] [↩ Keep it]
├─ 📊 Positions       -> open positions of all your wallets    (/positions)
├─ 🔔 Alert style     -> [Full] [Compact]                      (/notifymode)
├─ 👤 My plan         -> "Wallets tracked: 2 of 6"             (/plan)
└─ ❓ Help            -> full guide                            (/help)
```
 
## 3. Commands
 
| Command | Button | What it does | Built in change |
|---|---|---|---|
| `/start` | - | welcome, shows the menu, clears any stuck conversation | 03b |
| `/help` | ❓ Help | explains every command | 03b |
| `/menu` | - | shows the bottom keyboard again | 03b |
| `/cancel` | ✖ Cancel | leaves the current conversation | 03b |
| `/track 0xADDR [label]` | ➕ Track wallet | start tracking | 04 |
| `/untrack 0xADDR` | 🗑 under a wallet | stop tracking | 04 |
| `/list` | 📋 My wallets | your wallets, with buttons | 04 |
| `/positions [0xADDR]` | 📊 Positions | open positions | 08 |
| `/notifymode` | 🔔 Alert style | choose Full or Compact | 09 |
| `/plan` | 👤 My plan | wallets used and limit | 09 |
| `/adduser`, `/users` | - | admins only | 09 |
 
The list is published to Telegram's "/" menu by `commands.py`. Admin commands appear only in the admins' chats.
 
## 4. Flows
 
**Track with the button (a conversation, "FSM").**
Tap ➕ -> bot stores the state `TrackWallet.waiting_for_address`, sends `ASK_ADDRESS` with the one-button Cancel keyboard -> user sends `0x... label` -> handler calls `WalletService`, replies with `texts.wallet_result(code, ...)` and the main menu.
- `bad_address`: stay in the state so the user can retry.
- `added`, `duplicate`, `limit`: clear the state.
- `/start` and `/cancel` always clear the state.
 
**Track with the command.** `/track 0x... label` calls the same service, no state needed.
 
**List.** One message per wallet: label in bold, address in `<code>`, and `wallet_row_keyboard(wallet_id)` under it. No wallets: say so and point to ➕ Track wallet.
 
**Untrack (with confirmation).** 🗑 -> *edit that message's buttons* to `confirm_untrack_keyboard` -> ✅ calls the service and edits the text to "Stopped tracking ..." -> ↩ restores the original buttons.
 
**Alert style.** 🔔 -> `NOTIFY_PROMPT` + `notify_mode_keyboard(current)` -> tap -> save, edit the buttons so the ✓ moves, `callback.answer("Saved")`.
 
## 5. File map (one job per file)
 
All under `src/kairos_alerts/bot/`.
 
| File | One job | Tested |
|---|---|---|
| `texts.py` | every button label and message; `help_text()`, `plan_text()`, `wallet_result()` | yes |
| `commands.py` | the "/" menu and `set_commands()` | yes |
| `callbacks.py` | typed callback data: `WalletCb`, `ModeCb`, enums | yes |
| `states.py` | conversation states | yes |
| `keyboards/main_menu.py` | bottom keyboard | yes |
| `keyboards/cancel.py` | one-button Cancel keyboard | yes |
| `keyboards/wallets.py` | buttons under a wallet; untrack confirmation | yes |
| `keyboards/settings.py` | Full / Compact switch | yes |
| `handlers/start.py` | `/start`, `/menu` | yes |
| `handlers/help.py` | `/help` and the Help button | yes |
| `handlers/cancel.py` | `/cancel` and the Cancel button | yes |
| `handlers/fallback.py` | unknown text, outdated buttons (always last) | yes |
| `handlers/__init__.py` | `all_routers()`: the order handlers are tried | yes |
 
Later changes add `handlers/wallets.py` (04), `positions.py` (08), `settings.py` and `admin.py` (09), and insert their routers into `all_routers()` **before** `fallback`.
 
## 6. Coding rules
 
1. Wording lives only in `texts.py`. A handler compares with `Btn.X` and replies with a text from there.
2. A command and its button share one function through stacked decorators:
   ```python
   @router.message(Command("list"))
   @router.message(F.text == Btn.WALLETS)
   async def show_wallets(message: Message, ...): ...
   ```
3. Every callback handler calls `await callback.answer()` (or with text). Otherwise the button shows a loading spinner.
4. Edit in place for inline buttons (`edit_text`, `edit_reply_markup`). Send a new message in reply to typed input.
5. Callback data carries the wallet's **database id**, never the address (Telegram allows 64 bytes).
6. `fallback` is the last router. aiogram runs the first handler that matches.
7. Handlers contain no SQL: parse, call one service method, send one reply.
8. Dynamic text goes through `html.escape()`. `wallet_result()` and `plan_text()` already do it.
9. Each change adds its own strings to `texts.py`, its own line to `commands.py`, and its own line to the help text, in the same commit.
 
## 7. When a button does nothing: what to check
 
| Symptom | Likely cause |
|---|---|
| Button text sent, bot says "I did not understand" | Label in the handler differs from `Btn`, or the router is registered after `fallback` |
| Button shows a spinner forever | Missing `await callback.answer()` |
| Nothing happens at all, for you only | Whitelist middleware rejected the user ID |
| Message arrives as raw `<b>` tags | `parse_mode` not set to HTML in the factory |
| `message is not modified` error | Edited a message to identical content; catch it or skip the edit |
| Bot ignores an address you sent | The state was cleared (`/start` or restart; MemoryStorage forgets on restart) |
| Command missing from the "/" menu | Not in `commands.py`, or `set_commands()` not called at startup |
 
## 8. OpenSpec change 03b: `bot-ux-foundation`
 
Comes right after change 03. Move `/start` and `keyboards.py` out of 03: 03 keeps only the whitelist middleware and the factory, and the middleware replies with `texts.NOT_AUTHORIZED`.
 
**Why:** the first thing a user sees is the menu and the help; building it once, in separate small files, keeps every later change simple.
 
**Proposal prompt:**
> Adopt the front-end files from the UX bundle into `src/kairos_alerts/bot/`: `texts.py`, `commands.py`, `callbacks.py`, `states.py`, `keyboards/` (main_menu, cancel, wallets, settings), `handlers/` (start, help, cancel, fallback, and `all_routers()` with fallback last). In `bot/factory.py`: create the Bot with HTML as the default parse mode, build the Dispatcher with `settings=settings`, include `all_routers()`, and call `set_commands(bot, settings.allowed_user_ids)` once at startup. Make the whitelist middleware use `texts.NOT_AUTHORIZED`. Do not change the file contents without a failing test. Add `tests/bot/test_ux.py` and keep it green.
 
**Tasks:**
- [ ] Copy the bundle into the repo; run `uv run pytest tests/bot -q` (35 tests)
- [ ] Wire the factory as described; `Settings` must expose `max_wallets_per_user`
- [ ] Manual check in Telegram with your account and the second account
- [ ] In BotFather set the description and about text (section 10)
 
**Done when:** an allowed account sees the welcome message and the six-button menu after `/start`; the Help button and `/help` give the same answer; the "/" menu lists the commands; random text gets the "did not understand" reply; a stranger gets "You are not authorized to use it." for messages and buttons; all tests pass.
 
**Ask Claude to explain:** the difference between reply and inline keyboards; what callback data is and why it is limited to 64 bytes; what a router and handler order mean in aiogram; what an FSM state is.
 
## 9. Sentences to add to later changes
 
- **04 wallet-commands:** "Add `handlers/wallets.py`. `/track`, `/untrack` and `/list` also react to the buttons `Btn.TRACK` and `Btn.WALLETS` through stacked decorators. Tapping Track sets `TrackWallet.waiting_for_address`, sends `texts.ASK_ADDRESS` with `cancel_keyboard()`, and a handler for that state parses `address [label]`. Replies come from `texts.wallet_result`. `/list` sends one message per wallet with `wallet_row_keyboard(wallet_id)`; callbacks use `WalletCb`, confirm before untracking, edit messages in place and always answer the callback. Add `EMPTY_LIST` to `texts.py` and insert the router before fallback. Wallets need an `id` in `docs/db-contract.md`."
- **08 positions-command:** "Handle `/positions`, the `Btn.POSITIONS` button and `WalletAct.POSITIONS` callbacks in `handlers/positions.py`; answer the callback first, then send the result as a new message."
- **09 settings-and-admin:** "`/notifymode` and `Btn.ALERTS` send `texts.NOTIFY_PROMPT` with `notify_mode_keyboard(current)`; `ModeCb` saves the mode and edits the buttons. `/plan` and `Btn.PLAN` reply with `texts.plan_text`."
 
## 10. BotFather texts (copy and paste)
 
`/setdescription` (shown in an empty chat):
```
Real-time alerts when the Polymarket wallets you track place trades. Private bot for the Kairos team. Send /start to begin.
```
`/setabouttext` (shown on the bot's profile, max 120 characters):
```
Kairos: real-time Polymarket wallet trade alerts (team only).
```
 
## 11. Known limits
 
- Conversation state is kept in memory (`MemoryStorage`): a restart forgets who was mid-"Track". The user just taps the button again.
- Until changes 04, 08 and 09 land, the help text and "/" menu list commands that are not built yet, and those commands get the "did not understand" reply.
- Texts are English only.
 