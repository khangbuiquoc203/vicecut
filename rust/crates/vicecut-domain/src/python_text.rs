//! Python's text rules that ViceCut's answers depend on, copied exactly: what `str.isspace`,
//! `str.strip()`, `re`'s `\w` and `str.isprintable` accept, and what `repr` prints for a string or
//! a float. Error messages quote values with `{value!r}` and the API returns those messages, so
//! the Rust port prints them the same way.
//!
//! Every rule is checked against Python on every code point (`tests/fixtures/python_text.json`).
//! The general categories come from Unicode 16.0, Python 3.12's from Unicode 15.0: the test skips
//! the code points 15.0 leaves unassigned (rust/DECISIONS.md, ADR-023).

use std::fmt::Write as _;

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

#[cfg(test)]
mod tests;
