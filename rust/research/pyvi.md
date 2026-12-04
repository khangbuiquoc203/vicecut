# pyvi (Vietnamese word segmentation)

Researched 2026-12-04. Installed: pyvi 0.1.1 (MIT, github.com/trungtv/pyvi), sklearn-crfsuite 0.5.0,
python-crfsuite 0.9.12, scikit-learn.

## 1. How ViceCut uses it today

- `PyviWordGrouper.group(words)` (adapters/media/vi_words.py:32-56), chosen for Vietnamese in
  bootstrap/factories/rendering.py:87 (else `IdentityGrouper`).
- Each Whisper word is reduced to one syllable token: `re.sub(r"[\W_]+", "", text) or "x"` (:59-61);
  tokens joined by spaces; `pyvi.ViTokenizer.ViTokenizer.tokenize(text)` (:43, :54-55).
- Output use: `token.count("_") + 1` per space-separated token gives group sizes, handed to the
  domain's `merge_words(words, sizes)` (:47). Any exception -> words unchanged plus a warning (:44-46).
- So ViceCut only needs **the sequence of B_W / I_W decisions** per syllable, not pyvi's text.

What `tokenize` does (`pyvi/ViTokenizer.py`):
1. Load `models/words.txt` into bigram and trigram sets (lines of 2 or 3 space-separated syllables)
   (:16-22) and unpickle `models/pyvi3.pkl` (:23-24), an `sklearn_crfsuite.CRF`. Its pickle embeds
   the raw **CRFsuite binary model** under `__FILE_RESOURCE_DATA__`
   (`sklearn_crfsuite/_fileresource.py:51-73`).
2. `sylabelize` (:78-111): NFC-normalise, regex-split into tokens (abbreviations, specials, URLs,
   e-mails, numbers with separators, non-word chars, `\w+`). With ViceCut's cleaned input this is a
   plain split on spaces.
3. Features per position (:27-71): `bias=1.0`, `word.lower()`, `word.isupper()`, `word.istitle()`,
   `word.isdigit()`, for i-1: `-1:word.lower()`, `-1:word.istitle()`, `-1:word.isupper()`,
   `-1:word.bi_gram()` (bigram set lookup of the lower-cased pair), for i-2: `-2:word.tri_gram()`,
   and the mirror `+1:*`, `+2:word.tri_gram()`.
4. python-crfsuite converts a dict to attributes: string values become `"key=value"` with weight
   1.0; booleans become weight 1.0 / 0.0 (`pycrfsuite.ItemSequence` docstring).
5. Viterbi tag with CRFsuite; join with `_` when label is `I_W` and neither token is punctuation or
   starts with a digit and not (current is title-case while previous is not) (:118-128).

## 2. Rust options

| Option | Version / date | Licence | Notes |
|---|---|---|---|
| `crfs` (messense/crfs-rs) | 0.4.1, 2026-03-22 | MIT | "Pure Rust port of CRFsuite"; `Model::new(&bytes)`, `model.tagger()`, `tagger.tag(&xseq)` with `Attribute(name, value)` |
| `crfsuite` (messense/crfsuite-rs) | 0.3.2, 2026-01-31 | MIT | safe wrapper over the C CRFsuite (bundled C build) |
| `vn-nlp-tokenize` | 0.1.3, 2026-03-09 | (not checked) | different algorithm; not pyvi's model |
| `vwi-core` | 0.3.1, 2026-11-10 | (not checked) | Viterbi trellis segmenter; different model |

No Rust crate ships pyvi's model. A different segmenter would split compounds differently, which
changes subtitle line breaks and highlight units.

## 3. Recommendation

**Port pyvi's inference, reuse its model.** One-time maintainer step (in `scripts/`, Python): extract
the CRFsuite bytes from `pyvi3.pkl` into `pyvi3.crfsuite` and copy `words.txt`; commit both under
`rust/crates/vicecut-adapters/assets/pyvi/` with pyvi's MIT licence and SHA-256 checksums (pyvi
also bundles `models/vidiac.crfsuite` as a plain CRFsuite file, so the format is CRFsuite's own).
Rust side (~120 lines): build the same attribute names and values (exact strings including
`word.lower()=` prefix form, the boolean weights, Python's `str.istitle()` / `isupper()` /
`isdigit()` semantics on Unicode), tag with `crfs` (pure Rust, builds everywhere, no C toolchain),
apply the same join rule, return group sizes. Load lazily once (`OnceLock`).

Parity risk: **low to medium**. Exact parity needs: (a) the precise attribute string format
python-crfsuite feeds CRFsuite (docstring says `key=value`; confirm by listing the model's attribute
dictionary with `crfs` or `pycrfsuite.Tagger.info()` once), (b) Unicode case predicates identical to
Python's (`istitle` on Vietnamese with combining marks after NFC), (c) `crfs` reading the model file
produced by C CRFsuite 0.12 and giving identical Viterbi output (ties). Detection: record
`(syllables) -> group sizes` for several thousand lines taken from real transcripts and from
`words.txt` entries, plus title-case, digit and punctuation edge cases; require exact equality.

Fallback: `crfsuite` (C bindings, the same C code python-crfsuite uses) if `crfs` disagrees on any
recorded case; last resort `IdentityGrouper` (no segmentation), which the code already uses on error.

Open question: OK to commit the extracted model (`pyvi3.crfsuite` ~0.8 MB, `words.txt` ~0.35 MB) to the
repo with pyvi's MIT licence notice in the third-party notices?
