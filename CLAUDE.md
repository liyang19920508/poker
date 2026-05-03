# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Run the game

Open `tiandakeng.html` in any browser. No build step, dependencies, or server required.

## Project structure

Single-page poker game — one HTML file (`tiandakeng.html`) containing all HTML, CSS, and JavaScript, plus `bgm.mp3` for background music.

## Game rules — 填大坑

- 5 players (1 human + 4 AI), deck is 9/10/J/Q/K/A only (24 cards, no jokers)
- Each round: ante → 2 face-down cards → 1 face-up card → betting round → optional 4th/5th card with betting
- Hand rankings (by priority): bomb (four-of-a-kind) > triple > point sum
- Special mechanics: "跟分牌" (follow card when deck is empty), "踢注" (kick/raise, max 5 times per round)
- AI uses heuristic strength evaluation (estimated point total normalized to 0-1)

## Code architecture

Monolithic — everything in a single `<script>` block (~1200 lines):

| Section | Lines | Purpose |
|---|---|---|
| Constants & config | 571-577 | Suits, ranks, player names, positions |
| Game state | 627-662 | `G` global object and `createGameState()` |
| Deck utilities | 667-746 | `buildDeck()`, `drawCard()`, turn ordering |
| Hand evaluation | 749-793 | Bomb/triple/sum detection, `compareHands()` |
| UI rendering | 798-891 | `renderTable()`, card display, action panel |
| Game flow (async) | 936-1057 | `startGame()` → `startRound()` → `startBettingRound()` → `processTurn()` |
| Human input | 1092-1325 | Button generation, bet/kick UI, countdown timer (60s auto-action) |
| AI decisions | 1500-1623 | Heuristic strength-based fold/call/bet/kick logic |
| Settlement | 1627-1713 | Winner determination, pot distribution, result modal |

## Key patterns

- **Async game loop**: The entire game flow is driven by `async/await` with `delay(ms)` calls — no event-driven state machine. Each turn awaits player input (human via button click callback, AI via `delay`+direct call).
- **Global state**: `G` holds all mutable game state. Functions read/write `G` directly.
- **Callback bridging**: Human actions (`humanFold()`, `humanCall()`, etc.) are invoked by button `onclick`, then continue the async loop by calling `processTurn()` or `finishRound()`.
- **UI from state**: `renderTable()` is called after every state mutation to keep the DOM in sync.
- **Countdown**: 60-second timer per human turn; timeout triggers a default action (call/settle/bet).

## Common development tasks

- **Debug a rule**: Find the relevant async function (e.g., `startBettingRound` for betting flow, `finishRound` for settlement)
- **Tweak AI difficulty**: Adjust thresholds in `calcHandStrength()` and `aiDecision()` (lines ~1500-1623)
- **Change UI layout**: CSS is in the `<style>` block (lines 8-483), uses absolute positioning for player positions (bottom/left/top-left/top-right/right)
- **Modify betting limits**: Change `MAX_KICK_COUNT` (line 629) or multiplier ranges in `buildBetUI`/`buildKickUI`
- **Test a scenario**: Set initial state directly in the console via `G = createGameState(...)` or modify `startRound()`
