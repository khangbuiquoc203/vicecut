//! Every rule against what Python 3.12 answers (`tests/fixtures/python_text.json`, recorded by
//! `rust/tools/record_fixtures.py`).

use serde::Deserialize;

use super::*;

#[derive(Deserialize)]
struct Fixture {
    word: Vec<[u32; 2]>,
    printable: Vec<[u32; 2]>,
    space: Vec<[u32; 2]>,
    unassigned: Vec<[u32; 2]>,
    repr: Vec<ReprCase>,
    float_repr: Vec<FloatCase>,
}

#[derive(Deserialize)]
struct ReprCase {
    text: String,
    repr: String,
}

#[derive(Deserialize)]
struct FloatCase {
    bits: String,
    repr: String,
}

fn fixture() -> Fixture {
    serde_json::from_str(include_str!("../../tests/fixtures/python_text.json"))
        .expect("the fixture parses")
}

fn contains(ranges: &[[u32; 2]], code: u32) -> bool {
    ranges
        .binary_search_by(|[start, end]| {
            if *end < code {
                std::cmp::Ordering::Less
            } else if *start > code {
                std::cmp::Ordering::Greater
            } else {
                std::cmp::Ordering::Equal
            }
        })
        .is_ok()
}

/// Compares a rule with Python on every code point Python's Unicode table assigns.
fn assert_same_on_every_char(rule: fn(char) -> bool, python: &[[u32; 2]], unassigned: &[[u32; 2]]) {
    let differ: Vec<String> = (0..=u32::from(char::MAX))
        .filter_map(char::from_u32)
        .filter(|c| !contains(unassigned, u32::from(*c)))
        .filter(|c| rule(*c) != contains(python, u32::from(*c)))
        .take(10)
        .map(|c| format!("U+{:04X}", u32::from(c)))
        .collect();
    assert!(differ.is_empty(), "differs from Python on {differ:?}");
}

#[test]
fn word_characters_are_the_ones_python_re_matches() {
    let f = fixture();
    assert_same_on_every_char(py_is_word, &f.word, &f.unassigned);
}

#[test]
fn printable_characters_are_the_ones_python_accepts() {
    let f = fixture();
    assert_same_on_every_char(py_isprintable, &f.printable, &f.unassigned);
}

#[test]
fn spaces_are_the_ones_python_strips() {
    let f = fixture();
    assert_same_on_every_char(py_isspace, &f.space, &f.unassigned);
}

#[test]
fn strings_print_as_python_repr() {
    for case in fixture().repr {
        assert_eq!(py_repr(&case.text), case.repr, "repr of {:?}", case.text);
    }
}

#[test]
fn floats_print_as_python_repr() {
    for case in fixture().float_repr {
        let bits = u64::from_str_radix(&case.bits, 16).expect("hex bits");
        let x = f64::from_bits(bits);
        assert_eq!(
            py_float_repr(x),
            case.repr,
            "repr of the float with bits {bits:#x}"
        );
    }
}

#[test]
fn strip_removes_python_spaces_at_both_ends_only() {
    assert_eq!(py_strip("\x1c\u{3000} a b \u{85}\n"), "a b");
    assert_eq!(py_strip(" \u{200b}x"), "\u{200b}x");
}
