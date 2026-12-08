// (examples/: the shared examples both parts are tested on, v1.23 T5.)
// The sequence numbers of a state file that both gates take, and those both refuse (v1.23). One list, read
// by the main part's offline tests (register.test.ts) and by the helper's case in the kit (U1, which reads
// the text after SEQ_CASES_JSON = as JSON). `seq` is the number as it stands in the file, written
// as JSON text, so that each side parses it the way it parses a state file.
// The rule, the same on both sides: a whole number from 0 to 9007199254740991 (JavaScript's largest safe
// integer). A number written with ".0" is that whole number.
export const SEQ_CASES_JSON = `
[
 {"what": "zero", "seq": "0", "valid": true},
 {"what": "one", "seq": "1", "valid": true},
 {"what": "one, written 1.0", "seq": "1.0", "valid": true},
 {"what": "the largest allowed, 9007199254740991", "seq": "9007199254740991", "valid": true},
 {"what": "below zero", "seq": "-1", "valid": false},
 {"what": "a fraction", "seq": "1.5", "valid": false},
 {"what": "one above the largest allowed, 9007199254740992", "seq": "9007199254740992", "valid": false},
 {"what": "a number of 310 digits", "seq": "1000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000", "valid": false}
]
`
// The largest sequence number written. The writer goes on from it at 1 (see register.ts, nextSeq).
export const SEQ_MAX = 9007199254740991
