"""Restore a verified archive backup into a new private-repository seed folder."""
import argparse
from pathlib import Path

from archive_store import restore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backup', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    root = args.destination.resolve()
    public = (Path(__file__).resolve().parents[1] / 'site').resolve()
    if root == public or root.is_relative_to(public):
        parser.error('공개 사이트 안에는 비공개 상태를 만들 수 없습니다')
    if root.exists():
        parser.error('기존 폴더는 덮어쓰지 않습니다')
    restore(args.backup, root / 'archive.sqlite')
    print('검증된 DB와 원본 사진을 새 폴더에 복원했습니다. 비공개 저장소에만 보관하세요.')


if __name__ == '__main__':
    main()
