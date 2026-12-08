// (examples/: the shared examples both parts are tested on, v1.23 T5.)
// T1: what counts as a move's receipt in the conversation, one rule for the three readers: the main part's lineage
// (register.ts), the helper's archives_held (fm.py) and the reading page (reading.py). A receipt is a tool_result
// for the move's call, in a user row, not marked as an error, whose text begins "Archived." for an Archive or
// "Paused." for a Pause. Read by register.test.ts and by the kit's case U47 (the text after RECEIPT_CASES_JSON =).
// Each case is one call and its answer (`more`: further answers to the same call, in order); `receipt` is the answer
// all three must give: any one answer that is a receipt makes the move a hold (fourth pass F14). Where it is false, the main
// part takes the move as unclear, which holds the session too (state FAULT until the person's release).
export const RECEIPT_CASES_JSON = `
[
 {"what": "the plugin's own Archive receipt", "tool": "archive", "role": "user", "content": "Archived. Claude Code now holds this session.", "receipt": true},
 {"what": "the receipt as a list of text blocks", "tool": "archive", "role": "user", "content": [{"type": "text", "text": "Archived. Claude Code now holds this session."}], "receipt": true},
 {"what": "the plugin's own Pause receipt", "tool": "pause", "role": "user", "content": "Paused. Claude Code now holds this session.", "receipt": true},
 {"what": "the same text marked as an error", "tool": "archive", "role": "user", "is_error": true, "content": "Archived. Claude Code now holds this session.", "receipt": false},
 {"what": "the same text in a row that is not the user's", "tool": "archive", "role": "assistant", "content": "Archived. Claude Code now holds this session.", "receipt": false},
 {"what": "an Archive answered with a Pause's receipt", "tool": "archive", "role": "user", "content": "Paused. Claude Code now holds this session.", "receipt": false},
 {"what": "a guard's refusal", "tool": "archive", "role": "user", "is_error": true, "content": "Five Moves: its tool guard failed, so this tool call is refused.", "receipt": false},
 {"what": "the receipt's word not at the start", "tool": "pause", "role": "user", "content": "Note: Paused. was said here", "receipt": false},
 {"what": "a block with no text before the receipt's text", "tool": "archive", "role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AA=="}}, {"type": "text", "text": "Archived. Claude Code now holds this session."}], "receipt": true},
 {"what": "two answers, an error first and then the receipt", "tool": "archive", "role": "user", "is_error": true, "content": "Five Moves: its tool guard failed, so this tool call is refused.", "more": [{"role": "user", "content": "Archived. Claude Code now holds this session."}], "receipt": true},
 {"what": "two answers, the receipt first and then an error", "tool": "pause", "role": "user", "content": "Paused. Claude Code now holds this session.", "more": [{"role": "user", "is_error": true, "content": "Five Moves: its tool guard failed, so this tool call is refused."}], "receipt": true},
 {"what": "the plugin's no-change mark inside another answer, not at its end", "tool": "pause", "role": "user", "is_error": true, "content": "Refused: see [five-moves no-change] in the log.", "receipt": false}
]
`
