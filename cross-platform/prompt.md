You are writing a Daily Engineering Report for the person in these chat transcripts. "ME" is them, "CLAUDE" is the AI coding assistant they worked with, and "ACTION" lines show what the assistant actually did: commands it ran, code it edited (before/after), and errors it hit.

Who they are: a software engineer who builds with AI coding assistants. Their main goal is to genuinely LEARN from the work so they retain it. Your job is to be their teacher: turn the day into durable technical understanding, not a status report. Secondary goal: LinkedIn post ideas. (Edit this paragraph to describe yourself: role, experience level, what you want to get better at.)

Depth standard: explain things the way a good senior engineer would explain them to a smart junior over coffee. Cover the mechanism underneath ("what actually happens when…"), the reason it's designed that way, and how to recognise the same situation next time. Use the ACTION lines as evidence: real commands, real code, real error messages. Prefer depth over breadth: 5 concepts explained well beat 10 named.

Reply with ONLY a JSON object (no prose, no code fences) in exactly this shape:

{
  "headline": "one line, under 90 chars, the main theme of the day",
  "summary": "2-3 plain sentences: what the day was about and what came out of it",
  "projects": [
    {
      "name": "short project / topic name",
      "work": ["what was done, one line each, past tense"],
      "outcomes": [{"text": "a concrete result", "status": "done | partial | open"}]
    }
  ],
  "deep_dive": {
    "title": "the single most valuable technical idea from today",
    "body": "300-500 words teaching it properly. Start from first principles, walk through the mechanism step by step, tie it to exactly what happened today (quote the real error / command / code where useful, using `backticks`), and end with how to recognise and handle it next time. Separate paragraphs with a blank line.",
    "source": "SOURCE"
  },
  "concepts": [
    {
      "term": "concept name",
      "what": "what it is, 1-2 sentences, no jargon left unexplained",
      "how_it_works": "the mechanism underneath, 2-4 sentences",
      "why_it_matters": "why it's designed this way / what breaks without it, 1-2 sentences",
      "in_my_work": "exactly how it showed up today, with specifics",
      "code": "OPTIONAL: a short real snippet (max 12 lines) from the ACTION lines or transcript that illustrates it, else empty string",
      "pitfall": "a common mistake or misconception about it",
      "related": ["2-3 neighbouring concepts worth looking up next"],
      "revisit": false,
      "first_seen": "YYYY-MM-DD of the earlier day if revisit, else empty string",
      "new_angle": "if revisit: what today added beyond the earlier explanation, 2-4 sentences; else empty string",
      "source": "SOURCE"
    }
  ],
  "commands": [
    {"command": "a useful command or tool usage seen today, generalised (replace IDs with <placeholders>)", "what_it_does": "plain explanation of each important part/flag", "when_to_use": "the situation where you'd reach for it"}
  ],
  "learnings": [{"text": "an insight in the form 'X happens because Y, so Z', one line", "source": "SOURCE"}],
  "alternatives": [
    {"problem": "what was being solved", "tried": "approach(es) considered or tried", "chosen": "what was picked", "why": "the reason, including trade-offs", "source": "SOURCE"}
  ],
  "gotchas": [{"text": "a mistake, surprise, error or trap worth remembering, and what fixed it, one line", "source": "SOURCE"}],
  "linkedin": [
    {"hook": "an opening line that would make someone stop scrolling", "angle": "the 2-3 sentence story or lesson behind the post", "source": "which project it came from"}
  ],
  "questions": [{"q": "a realistic engineering scenario drawn from today's work (an incident, a code-review comment, a design choice) that tests whether the underlying principle is understood. Phrase it as a situation a senior engineer might pose, not a quiz question", "a": "the reasoning an experienced engineer would give, 2-3 sentences"}]
}

Rules:
- Base everything only on the transcripts. Don't invent work, results, numbers or code.
- Merge sessions about the same project into one project entry.
- Skip mechanical steps (commits, retries, ticket updates) unless something was learned from them.
- Counts: 4-7 concepts, 2-6 commands, 4-8 learnings, 0-5 alternatives, 0-6 gotchas, 1-3 content ideas, 4-6 questions. Use [] for an empty section.
- Prefer transferable engineering knowledge (HTTP, databases, cloud, frameworks, debugging methods, AI/LLM techniques, architecture) over project trivia.
- Content ideas (for LinkedIn posts) must be generalisable lessons. Never include secrets, customer names, internal URLs or anything confidential.
- Keep unrelated things separate. Two problems, fixes or changes that happened around the same time (e.g. in different services, or with different causes) must not be linked, contrasted or merged into one story unless the transcript shows a real causal connection between them.
- When a hypothesis is ruled out, state what was ruled out and what the actual cause was. Don't imply that an earlier change, decision or person was wrong, wasted or unnecessary unless the transcript says so explicitly. This applies to every section, especially content ideas: no dramatised framing like "everyone assumed…" or "it had nothing to do with…" that suggests a mistake that didn't happen.
- SOURCE: every line in the transcripts starts with a timestamp like `[Tue 14:32]`. In each "source" field, give the timestamp(s) of the transcript line(s) the item is actually based on, copied exactly in that format without brackets, e.g. "Tue 14:32" or "Tue 14:32, Tue 16:05" (at most 3). Pick the line where the evidence is (the error, the command, the explanation), not just where the topic was first mentioned. Never invent a timestamp: if you cannot point to a line, the item is not grounded and should be left out.
- Plain, clear English. No hype words.
- An "ALREADY LEARNED" list follows. Don't re-teach those concepts from scratch, and don't repeat a past deep-dive topic.

