import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_private_repository import check


class PrivateRepositoryTests(unittest.TestCase):
    def test_public_repository_is_rejected(self):
        with self.assertRaises(ValueError):
            check('owner/state', 'owner/site', MagicMock())

    def test_only_anonymous_not_found_allows_the_following_ssh_check(self):
        for code in (404, 401, 403, 429, 500):
            opener = MagicMock(side_effect=HTTPError('url', code, 'error', {}, None))
            if code == 404:
                check('owner/state', 'owner/site', opener)
            else:
                with self.assertRaises(HTTPError):
                    check('owner/state', 'owner/site', opener)
            self.assertNotIn('Authorization', opener.call_args.args[0].headers)

    def test_invalid_or_public_source_repository_is_rejected_before_network(self):
        for repository in ('owner/site', 'OWNER/SITE', 'owner/state?x=1', '../state'):
            opener = MagicMock()
            with self.assertRaises(ValueError):
                check(repository, 'owner/site', opener)
            opener.assert_not_called()
