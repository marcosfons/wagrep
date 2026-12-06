# Changelog

All notable changes to wagrep. Versions follow [Semantic Versioning](https://semver.org);
`wagrep --version` prints the current one.

## [2.1.0] - 2026-12-06

Fewer follow-up calls for agents: a study of 733 agent calls found that three
in four were followed by another call only to work on wagrep's output (open
the attachment, see the context, try other terms or chats, count). The first
call now does that step.

### Added
- A search with 5 hits or fewer prints them whole, with 2 messages around each.
- Agents get the path of the attachments shown, and the text of the documents
  shown (up to 1,200 characters), when there are few of them.
- No message has every term: stderr gives each term's count and the messages
  with any of them are shown.
- Nothing in the `-c` chat: stderr counts the hits in other chats and shows
  them when there are 10 or fewer.
- When every match fits, agents get a totals line on stderr: count, first and
  last time, counts per chat, sender, type and day.
- `--by day|week|month|weekday|hour|sender|chat|type` (also on `stats`): every
  group with its count.
- `--transcribe` on a search: transcribes the voice notes among the hits (newest
  10, at most 10 minutes of audio) and prints them with their text. Searches
  that show untranscribed voice notes name their ids on stderr.
- `wagrep chats` lists the chats asked for most first; an ambiguous `-c` names
  the matching chats.

### Changed
- `ctx` prints whole messages (`-A` is still accepted).
- Reading a chat without terms prints whole messages.
- `transcribe --setup local` keeps the API url and key, and `--setup api`
  without `--key` reuses the saved key. A local virtualenv whose Python was
  removed (a Homebrew upgrade) is reported as such, not as "not set up".

## [2.0.0] - 2026-11-07

First public release: a rewrite of the original single-file `wagrep` script.

### Added
- Local index (SQLite FTS5 trigram, accent-folded) with incremental sync driven
  by Core Data change counters; typical searches take a few milliseconds.
- Output budget for AI agents: inside Claude Code and similar tools output is
  capped and the rest is summarized by chat, sender, type and day on stderr.
- Typo-tolerant retry when nothing matches, separator-insensitive codes
  (`LA 3021` = `LA3021`), `-o` any-term, `-e` regex, `-k` context, `-f` sender.
- Search inside PDFs, Office files and plain-text attachments.
- Decoding of edits, reactions, polls, deleted messages, business templates,
  locations, round video notes, real document filenames and page counts.
- `#id` on every message, used by `ctx`, `show`, `open`, `path` and `transcribe`.
- `wagrep transcribe`: explicit, on-demand voice note transcription through any
  OpenAI-compatible API or a local faster-whisper (`--setup api|local`).
- Index scope preferences: index recent history by default, chosen chats in
  full (`wagrep index --default`, `wagrep chats --keep/--skip`).
- `wagrep pick` (fzf), `wagrep stats`, `wagrep sql`, `wagrep guide`.

### Kept
- The original flags (`-c -x -s -u -n -m -t -A -C -l --media --files --json
  --csv --extract`) behave as before.

[2.1.0]: https://github.com/marcosfons/wagrep/releases/tag/v2.1.0
[2.0.0]: https://github.com/marcosfons/wagrep/releases/tag/v2.0.0
