//! Shared close-evidence encoding, hook fix table and reply cap.
use crate::plugin::Evidence;

pub use crate::hook::{fix, Fix, Owner};
pub use crate::wire::HOOK_ACTIONS_MAX;

/// Match the journal's existing compact, sorted, ASCII-escaped JSON encoding.
fn ascii_json(value: &serde_json::Value) -> String {
    use std::fmt::Write;
    let mut result = String::new();
    for character in value.to_string().chars() {
        if character >= '\u{7f}' {
            for unit in character.encode_utf16(&mut [0; 2]).iter() {
                write!(&mut result, "\\u{unit:04x}").expect("writing to a String cannot fail");
            }
        } else {
            result.push(character);
        }
    }
    result
}

/// Encode typed close evidence at the journal boundary in the established canonical form.
pub fn encode_evidence(evidence: &Evidence) -> String {
    ascii_json(&serde_json::to_value(evidence).expect("typed evidence serializes"))
}

#[cfg(test)]
mod evidence_tests {
    use super::encode_evidence;
    use crate::plugin::{Evidence, Merged, Sha};

    #[test]
    fn evidence_uses_the_tagged_journal_shape() {
        let sha = "0123456789abcdef0123456789abcdef01234567";
        let evidence = Evidence::Merged(Merged {
            sha: Sha::parse(sha).unwrap(),
        });
        assert_eq!(
            encode_evidence(&evidence),
            format!(r#"{{"kind":"merged","sha":"{sha}"}}"#)
        );
    }
}
