//! Python's text rules that ViceCut's answers depend on, copied exactly: what `str.isspace`,
//! `str.strip()`, `re`'s `\w` and `str.isprintable` accept, what `repr` and `{x:g}` print, and
//! what `re.fullmatch` matches. Error messages quote values with `{value!r}` and the API returns
//! those messages, so the Rust port prints them the same way.
//!
//! Every rule is checked against Python on every code point (`tests/fixtures/python_text.json`).
//! The general categories come from Unicode 16.0, Python 3.12's from Unicode 15.0: the test skips
//! the code points 15.0 leaves unassigned (rust/DECISIONS.md, ADR-023).

use std::fmt::Write as _;

use regex::Regex;
use unicode_general_category::{GeneralCategory as Gc, get_general_category};

/// `str.isspace`, which `str.split()` and `str.strip()` use: Unicode `White_Space` plus the
/// separators U+001C to U+001F, which Rust's `char::is_whitespace` leaves out.
#[must_use]
pub fn py_isspace(c: char) -> bool {
    c.is_whitespace() || ('\x1c'..='\x1f').contains(&c)
}

/// `str.strip()` with no argument.
#[must_use]
pub fn py_strip(text: &str) -> &str {
    text.trim_matches(py_isspace)
}

/// `str.split()` with no argument: runs of [`py_isspace`] separate, empty pieces are dropped.
pub fn py_split(text: &str) -> impl Iterator<Item = &str> {
    text.split(py_isspace).filter(|piece| !piece.is_empty())
}

/// A character `re` matches with `\w` in a `str` pattern: `str.isalnum()` or `_`. Unlike Rust's
/// `regex`, combining marks are not word characters, and numbers such as `½` are.
#[must_use]
pub fn py_is_word(c: char) -> bool {
    c == '_'
        || matches!(
            get_general_category(c),
            Gc::UppercaseLetter
                | Gc::LowercaseLetter
                | Gc::TitlecaseLetter
                | Gc::ModifierLetter
                | Gc::OtherLetter
                | Gc::DecimalNumber
                | Gc::LetterNumber
                | Gc::OtherNumber
        )
}

/// `str.isprintable` for one character: anything but controls, format characters, surrogates,
/// private use, unassigned code points and separators other than the plain space.
#[must_use]
pub fn py_isprintable(c: char) -> bool {
    c == ' '
        || !matches!(
            get_general_category(c),
            Gc::Control
                | Gc::Format
                | Gc::Surrogate
                | Gc::PrivateUse
                | Gc::Unassigned
                | Gc::LineSeparator
                | Gc::ParagraphSeparator
                | Gc::SpaceSeparator
        )
}

/// `repr(text)`: single quotes unless the text holds a `'` and no `"`; backslash escapes for the
/// quote, `\`, tab, newline, carriage return and every character that is not printable.
#[must_use]
pub fn py_repr(text: &str) -> String {
    let quote = if text.contains('\'') && !text.contains('"') {
        '"'
    } else {
        '\''
    };
    let mut out = String::with_capacity(text.len() + 2);
    out.push(quote);
    for c in text.chars() {
        push_repr_char(&mut out, c, quote);
    }
    out.push(quote);
    out
}

fn push_repr_char(out: &mut String, c: char, quote: char) {
    match c {
        '\\' => out.push_str("\\\\"),
        '\t' => out.push_str("\\t"),
        '\n' => out.push_str("\\n"),
        '\r' => out.push_str("\\r"),
        _ if c == quote => {
            out.push('\\');
            out.push(c);
        }
        ' '..='~' => out.push(c),
        _ if !c.is_ascii() && py_isprintable(c) => out.push(c),
        _ => push_escape(out, u32::from(c)),
    }
}

/// `\xhh`, `\uhhhh` or `\Uhhhhhhhh`, the shortest that holds the code point.
fn push_escape(out: &mut String, code: u32) {
    // Writing to a `String` cannot fail.
    let _ = match code {
        0..=0xff => write!(out, "\\x{code:02x}"),
        0x100..=0xffff => write!(out, "\\u{code:04x}"),
        _ => write!(out, "\\U{code:08x}"),
    };
}

/// `repr(x)` for a float: the shortest digits that read back as `x` (as Rust prints them), in
/// fixed notation with at least one decimal (`3600.0`) when the exponent is from -4 to 15, and
/// otherwise in Python's exponent notation (`1e-05`, `1.5e+16`).
#[must_use]
pub fn py_float_repr(x: f64) -> String {
    if x.is_nan() {
        return "nan".to_owned();
    }
    if x.is_infinite() {
        return if x > 0.0 { "inf" } else { "-inf" }.to_owned();
    }
    let scientific = format!("{x:e}");
    let (mantissa, exponent) = scientific.split_once('e').unwrap_or((&scientific, "0"));
    let exponent: i32 = exponent.parse().unwrap_or(0);
    if (-4..16).contains(&exponent) {
        let fixed = format!("{x}");
        if fixed.contains('.') {
            fixed
        } else {
            fixed + ".0"
        }
    } else {
        let sign = if exponent < 0 { '-' } else { '+' };
        format!("{mantissa}e{sign}{:02}", exponent.unsigned_abs())
    }
}

/// `format(x, "g")`: six significant digits without trailing zeros, in fixed notation when the
/// exponent is from -4 to 5 (`3650`, `0.0001`) and otherwise as `1e+06` or `1.234e-05`.
#[must_use]
pub fn py_format_g(x: f64) -> String {
    if !x.is_finite() {
        return py_float_repr(x);
    }
    let scientific = format!("{x:.5e}");
    let (mantissa, exponent) = scientific.split_once('e').unwrap_or((&scientific, "0"));
    let exponent: i32 = exponent.parse().unwrap_or(0);
    if (-4..6).contains(&exponent) {
        let decimals = usize::try_from(5 - exponent).unwrap_or(0);
        trim_zeros(&format!("{x:.decimals$}")).to_owned()
    } else {
        let sign = if exponent < 0 { '-' } else { '+' };
        format!(
            "{}e{sign}{:02}",
            trim_zeros(mantissa),
            exponent.unsigned_abs()
        )
    }
}

fn trim_zeros(number: &str) -> &str {
    if number.contains('.') {
        number.trim_end_matches('0').trim_end_matches('.')
    } else {
        number
    }
}

/// A `regex` that matches what Python's `re.fullmatch(pattern, text)` matches. Python's `\w`,
/// `\W`, `\s` and `\S` become explicit classes (`\w` is letters, numbers and `_`, the categories
/// `py_is_word` uses; `\s` adds U+001C to U+001F), nested where they sit inside a class. `\d` is
/// `\p{Nd}` in both. Python's `\b` has no counterpart and is refused.
///
/// # Errors
/// The `regex` error for a pattern it cannot compile, or one that uses `\b` or `\B`.
pub fn py_fullmatch_regex(pattern: &str) -> Result<Regex, regex::Error> {
    let mut rust = String::with_capacity(pattern.len() + 16);
    let mut chars = pattern.chars();
    while let Some(c) = chars.next() {
        if c != '\\' {
            rust.push(c);
            continue;
        }
        let escaped = chars.next().unwrap_or('\\');
        if matches!(escaped, 'b' | 'B') {
            let refused = format!("Python's word boundary \\{escaped} in {pattern}");
            return Err(regex::Error::Syntax(refused));
        }
        push_python_escape(&mut rust, escaped);
    }
    Regex::new(&format!(r"\A(?:{rust})\z"))
}

fn push_python_escape(rust: &mut String, escaped: char) {
    match escaped {
        'w' => rust.push_str(r"[\p{L}\p{N}_]"),
        'W' => rust.push_str(r"[^\p{L}\p{N}_]"),
        's' => rust.push_str(r"[\s\x1C-\x1F]"),
        'S' => rust.push_str(r"[^\s\x1C-\x1F]"),
        _ => {
            rust.push('\\');
            rust.push(escaped);
        }
    }
}

#[cfg(test)]
mod tests;
