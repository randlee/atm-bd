import unittest
from types import SimpleNamespace

from atm_bd.session_start.session_start_shared import build_tmux_pane_warning


def completed(stdout: str, returncode: int = 0) -> SimpleNamespace:
    return SimpleNamespace(stdout=stdout, returncode=returncode)


class SessionStartSharedTests(unittest.TestCase):
    def test_returns_none_when_context_missing(self) -> None:
        self.assertIsNone(
            build_tmux_pane_warning(
                atm_team="atm-dev",
                atm_identity="arch-ctm",
                tmux_pane=None,
            )
        )

    def test_returns_none_when_command_fails(self) -> None:
        self.assertIsNone(
            build_tmux_pane_warning(
                atm_team="atm-dev",
                atm_identity="arch-ctm",
                tmux_pane="%14",
                run=lambda *args, **kwargs: completed("", returncode=1),
            )
        )

    def test_returns_none_when_json_invalid(self) -> None:
        self.assertIsNone(
            build_tmux_pane_warning(
                atm_team="atm-dev",
                atm_identity="arch-ctm",
                tmux_pane="%14",
                run=lambda *args, **kwargs: completed("{not json"),
            )
        )

    def test_returns_none_when_match(self) -> None:
        payload = '{"team":"atm-dev","members":[{"name":"arch-ctm","tmux_pane_id":"%14"}]}'
        self.assertIsNone(
            build_tmux_pane_warning(
                atm_team="atm-dev",
                atm_identity="arch-ctm",
                tmux_pane="%14",
                run=lambda *args, **kwargs: completed(payload),
            )
        )

    def test_returns_warning_when_mismatch(self) -> None:
        payload = '{"team":"atm-dev","members":[{"name":"arch-ctm","tmux_pane_id":"%9"}]}'
        self.assertEqual(
            build_tmux_pane_warning(
                atm_team="atm-dev",
                atm_identity="arch-ctm",
                tmux_pane="%14",
                run=lambda *args, **kwargs: completed(payload),
            ),
            "#warning Tmux pane-id mismatch. TMUX_PANE=%14  atm pane=%9.  use 'atm teams update-member atm-dev arch-ctm --pane-id %14' to fix and restore cross-team messaging.",
        )


if __name__ == "__main__":
    unittest.main()
