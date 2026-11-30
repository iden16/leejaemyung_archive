"""Reject publicly readable state repositories; SSH checkout separately proves access."""
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def check(repository, public_repository, opener=urlopen):
    if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*', repository)
            or repository.lower() == public_repository.lower()):
        raise ValueError('Invalid private state repository')
    # No token: a successful SSH checkout plus an anonymous 404 proves non-public access.
    request = Request('https://api.github.com/repos/' + repository,
                      headers={'Accept': 'application/vnd.github+json',
                               'User-Agent': 'LeeJaemyungArchive'})
    try:
        with opener(request, timeout=30):
            raise ValueError('State repository is publicly accessible; collection stopped')
    except HTTPError as exc:
        exc.close()
        if exc.code != 404:
            raise


if __name__ == '__main__':
    check(os.environ['STATE_REPO'], os.environ['GITHUB_REPOSITORY'])
    print('Anonymous access rejected; authenticated SSH checkout is also required')
