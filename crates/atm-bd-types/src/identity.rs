//! Identity comparisons shared by hooks and phase reports.

/// Whether a bead assignee names the same agent and team as `agent`.
///
/// A bare bead assignee belongs to the hook team. `agent` may be either a bare
/// identity, paired with `agent_team`, or a qualified `name@team` address.
pub fn same_agent(assignee: Option<&str>, agent: &str, agent_team: &str, hook_team: &str) -> bool {
    let Some(assignee) = assignee.filter(|name| !name.is_empty()) else {
        return false;
    };
    let (agent, team) = agent
        .split_once('@')
        .filter(|(name, team)| !name.is_empty() && !team.is_empty())
        .unwrap_or((agent, agent_team));
    let (assigned_agent, assigned_team) = assignee
        .split_once('@')
        .filter(|(name, team)| !name.is_empty() && !team.is_empty())
        .unwrap_or((assignee, hook_team));
    agent == assigned_agent && team == assigned_team
}

#[cfg(test)]
mod tests {
    use super::same_agent as matches;

    #[test]
    fn test_same_agent() {
        let cases = [
            (Some("comp"), "comp", "sc-compose", true),
            (Some("comp@sc-compose"), "comp", "sc-compose", true),
            (Some("comp@hermes"), "comp", "hermes", true),
            (Some("comp"), "comp", "hermes", false),
            (Some("comp@sc-compose"), "comp", "hermes", false),
            (Some("comp@hermes"), "comp", "sc-compose", false),
            (Some("comp"), "other", "sc-compose", false),
            (None, "comp", "sc-compose", false),
        ];
        for (assignee, agent, agent_team, expected) in cases {
            assert_eq!(matches(assignee, agent, agent_team, "sc-compose"), expected);
        }
    }
}
