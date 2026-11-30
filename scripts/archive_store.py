"""Append-only record versions, a durable collection queue, and verified SQLite backups."""
import hashlib
import json
import os
import shutil
import sqlite3
from bisect import bisect_right
from collections import deque
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from media import OBJECT_NAME


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def checksum(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@contextmanager
def exclusive_run(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'collector.lock').open('a+b') as stream:
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
          PRAGMA journal_mode=WAL;
          PRAGMA foreign_keys=ON;
          CREATE TABLE IF NOT EXISTS versions (
            hash TEXT PRIMARY KEY, document TEXT NOT NULL, captured_at TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS records (
            url TEXT PRIMARY KEY, hash TEXT NOT NULL REFERENCES versions(hash),
            state TEXT NOT NULL, first_seen TEXT NOT NULL, checked_at TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS queue (
            url TEXT PRIMARY KEY, context TEXT NOT NULL, attempted_at TEXT, outcome TEXT);
          CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        ''')

    def close(self):
        self.db.close()

    def get(self, key, default=None):
        row = self.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)', (key, encoded(value)))

    def enqueue(self, context):
        url = context['url']
        old = self.db.execute('SELECT context FROM queue WHERE url=?', (url,)).fetchone()
        if old:
            prior = json.loads(old[0])
            if 'trips' in context:
                trips = {t['id']: t for t in prior.get('trips', []) + context['trips']}
                context = {**context, 'trips': list(trips.values())}
            context = {**prior, **context}
            if prior == context:
                return
        with self.db:
            self.db.execute('''INSERT INTO queue(url,context) VALUES (?,?)
                ON CONFLICT(url) DO UPDATE SET context=excluded.context''', (url, encoded(context)))

    def pending(self, now, limit, source=None, *, available_sources=None, advance=False):
        from collect import source_for_url
        if limit <= 0 or (available_sources is not None and not available_sources):
            return []
        rows = self.db.execute('''SELECT context, attempted_at IS NULL FROM queue WHERE attempted_at IS NULL
          OR julianday(?) - julianday(attempted_at) >= CASE
            WHEN outcome='ok' THEN 30 WHEN outcome='restricted' THEN 7 ELSE 1 END
          ORDER BY attempted_at IS NOT NULL, attempted_at, rowid''', (now,))
        buckets = {}
        for row in rows:
            item = json.loads(row[0])
            if source is not None or available_sources is not None:
                owner = source_for_url(item['url'])
                if (source is not None and owner != source) or (available_sources is not None and owner not in available_sources):
                    continue
            category = '순방 기록' if item.get('trips') else item.get('category', '기타')
            key = (category, row[1])
            if key not in buckets:
                buckets[key] = deque()
            if len(buckets[key]) < limit:
                buckets[key].append(item)
        # Resume across scheduled runs, even when the run limit is one record.
        cursor_key = 'queue:rotation:' + (source or 'all')
        keys = sorted(buckets)
        rotation = deque(keys)
        rotation.rotate(-bisect_right(keys, tuple(self.get(cursor_key, []))))
        result = []
        while rotation and len(result) < limit:
            key = rotation.popleft()
            result.append(buckets[key].popleft())
            if buckets[key]:
                rotation.append(key)
        if advance and result:
            self.set(cursor_key, key)
        return result

    def queue_media_upgrade(self):
        if self.get('mediaVersion', 0) >= 1:
            return
        urls = []
        for row in self.db.execute('SELECT r.url,v.document FROM records r JOIN versions v ON r.hash=v.hash'):
            record = json.loads(row['document'])['record']
            if record.get('category') in ('대통령 사진', '영상', '연설문', 'SNS 글') and 'photos' not in record:
                urls.append((row['url'],))
        with self.db:
            self.db.executemany('UPDATE queue SET attempted_at=NULL,outcome=NULL WHERE url=?', urls)
        self.set('mediaVersion', 1)

    def save(self, record, evidence, now):
        record = {k: v for k, v in record.items() if k not in ('validUntil', 'checkedAt')}
        doc = encoded({'record': record, 'evidence': evidence})
        digest = hashlib.sha256(doc.encode()).hexdigest()
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?)', (digest, doc, now))
            self.db.execute('''INSERT INTO records VALUES (?,?,'active',?,?)
              ON CONFLICT(url) DO UPDATE SET hash=excluded.hash,state='active',checked_at=excluded.checked_at''',
                            (record['url'], digest, now, now))
            self.db.execute("UPDATE queue SET attempted_at=?, outcome='ok' WHERE url=?", (now, record['url']))
        return digest

    def outcome(self, url, outcome, now):
        with self.db:
            self.db.execute('UPDATE queue SET attempted_at=?,outcome=? WHERE url=?', (now, outcome, url))
            # 404/offline never means revoked permission. Keep the licensed prior version.
            # A later network failure must not release an existing rights hold.
            self.db.execute("UPDATE records SET state=? WHERE url=? AND state!='restricted'", (outcome, url))

    def export(self, now, statuses):
        from archive_index import build
        items = []
        held_sources = {key.removeprefix('hold:') for key, value in
                        self.db.execute("SELECT key,value FROM settings WHERE key LIKE 'hold:%'") if json.loads(value)}
        for row in self.db.execute('''SELECT r.*,v.document,q.context FROM records r
          JOIN versions v ON r.hash=v.hash LEFT JOIN queue q ON q.url=r.url'''):
            doc = json.loads(row['document'])
            item = doc['record']
            if row['state'] == 'restricted' or item['source'] in held_sources:
                continue
            if row['context']:
                item['trips'] = json.loads(row['context']).get('trips', [])
            item.update(archiveHash=row['hash'], firstSeen=row['first_seen'], checkedAt=row['checked_at'],
                        sourceState=row['state'], archived=True)
            items.append(item)
        counts = self.db.execute('SELECT COUNT(*) FROM records').fetchone()[0]
        pending = self.db.execute('SELECT COUNT(*) FROM queue WHERE attempted_at IS NULL').fetchone()[0]
        return {'version': 2, 'generatedAt': now, 'items': sorted(items, key=lambda x: (x['date'], x['id']), reverse=True),
                'sources': statuses, 'browse': build(items), 'preservation': {'stored': counts, 'pending': pending,
                'versions': self.db.execute('SELECT COUNT(*) FROM versions').fetchone()[0],
                'lastBackup': self.get('lastBackup'),
                'photoFiles': len({p['file'] for item in items for p in item.get('photos', [])}),
                'videoEmbeds': sum(bool(item.get('videoId')) for item in items)}}

    def export_media(self, items, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        names = {p['file'] for item in items for p in item.get('photos', [])}
        copy_objects(self.path.parent / 'objects', directory, names)
        # Remove only generated public copies; private originals and history remain intact.
        for path in directory.iterdir():
            if path.is_file() and OBJECT_NAME.fullmatch(path.name) and path.name not in names:
                path.unlink()

    def backup(self, directory):
        directory = Path(directory).resolve()
        if directory == self.path.resolve().parent:
            raise ValueError('백업은 데이터베이스와 별도 폴더를 사용하세요')
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')
        target = directory / f'archive-{stamp}.sqlite'
        temporary = target.with_suffix('.tmp')
        try:
            with closing(sqlite3.connect(temporary)) as dest:
                self.db.backup(dest)
            copy_objects(self.path.parent / 'objects', directory / 'objects', object_names(temporary))
            verify_database(temporary)
            digest = checksum(temporary)
            temporary.replace(target)
            target.with_suffix('.sha256').write_text(digest + '\n', encoding='ascii')
        finally:
            temporary.unlink(missing_ok=True)
        return target


def verify_database(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('백업 데이터베이스 무결성 오류')
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('백업 참조 무결성 오류')
        for digest, document in db.execute('SELECT hash,document FROM versions'):
            if hashlib.sha256(document.encode()).hexdigest() != digest:
                raise ValueError('보존 자료 해시 불일치')
    for name in object_names(path):
        verify_object(Path(path).parent / 'objects', name)


def object_names(database):
    names = set()
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        for row in db.execute('SELECT document FROM versions'):
            names.update(p['file'] for p in json.loads(row[0])['record'].get('photos', []))
    return names


def verify_object(directory, name):
    if not OBJECT_NAME.fullmatch(name):
        raise ValueError('보존 이미지 파일명 오류')
    path = Path(directory) / name
    if checksum(path) != name.split('.')[0]:
        raise ValueError('보존 이미지 해시 불일치')
    return path


def copy_objects(source, destination, names):
    destination = Path(destination)
    for name in names:
        original = verify_object(source, name)
        destination.mkdir(parents=True, exist_ok=True)
        target = destination / name
        if not target.exists():
            temp = target.with_suffix('.tmp')
            shutil.copyfile(original, temp)
            if checksum(temp) != name.split('.')[0]:
                raise ValueError('이미지 복사 검증 실패')
            temp.replace(target)
        verify_object(destination, name)


def verify_backup(path):
    path = Path(path)
    expected = path.with_suffix('.sha256').read_text(encoding='ascii').strip()
    if checksum(path) != expected:
        raise ValueError('백업 파일 체크섬 불일치')
    verify_database(path)


def mirror_backup(path, directory):
    verify_backup(path)
    target = Path(directory).resolve() / path.name
    if target == path.resolve():
        raise ValueError('두 번째 백업 위치가 원본 백업과 같습니다')
    target.parent.mkdir(parents=True, exist_ok=True)
    copy_objects(path.parent / 'objects', target.parent / 'objects', object_names(path))
    temp = target.with_suffix('.tmp')
    shutil.copyfile(path, temp)
    if checksum(temp) != checksum(path):
        raise ValueError('두 번째 백업 복사 검증 실패')
    temp.replace(target)
    shutil.copyfile(path.with_suffix('.sha256'), target.with_suffix('.sha256'))
    verify_backup(target)
    return target


def restore(path, target):
    verify_backup(path)
    target = Path(target)
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    copy_objects(Path(path).parent / 'objects', target.parent / 'objects', object_names(path))
    # Exclusive creation: never overwrite the live archive during a recovery drill.
    with target.open('xb') as output, Path(path).open('rb') as source:
        shutil.copyfileobj(source, output)
    verify_database(target)
