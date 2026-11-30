"""Render the approved pencil-illustration film locally; no upload or source collection."""
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent / 'leejaemyung_video_preview'
SCENES = [
    ('origins', 0, 6, '1964', '경북 안동에서\n태어나다', '1964년 12월 22일 출생'),
    ('origins', 1, 6, '1976', '성남으로 옮겨\n공장에서 일하다', '초등학교 졸업 후 성남으로 이주\n소년공으로 일하며 공부를 이어가다'),
    ('learning', 0, 7, '1978 — 1986', '공부를 이어가다', '1978·1980년 검정고시 합격\n1982년 중앙대학교 법학과 입학\n1986년 졸업·사법시험 합격'),
    ('lawyer', None, 7, '1989 — 1994', '변호사와\n시민활동가로', '1989년 변호사 개업\n인권·노동 분야 활동\n1994년 성남 참여연대 집행위원장'),
    ('local', 0, 7, '2010 · 2014', '성남시장', '2010년 제19대 성남시장 취임\n2014년 제20대 성남시장 취임'),
    ('local', 1, 7, '2018', '경기도지사', '2018년 7월\n제35대 경기도지사 취임'),
    ('leadership', 0, 5, '2022.03.09', '제20대 대통령 선거', '더불어민주당 후보로 출마\n선거 결과: 낙선'),
    ('leadership', 1, 5, '2022.06 · 2024.04', '국회의원 당선', '인천 계양을 보궐선거에서 첫 당선\n2024년 같은 지역구에서 재선'),
    ('leadership', 0, 5, '2022.08 · 2024.08', '더불어민주당\n대표 선출', '2022년 8월 28일 첫 선출\n2024년 8월 18일 연임'),
    ('oath', None, 6, '2025.06.04', '제21대\n대통령 당선', '대통령 임기 시작\n국회의사당 로텐더홀에서 취임선서'),
]


def run(args):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error',
                    '-nostdin', '-y', *args], cwd=WORK, check=True)


def main():
    WORK.mkdir(exist_ok=True)
    (WORK / 'captions').mkdir(exist_ok=True)
    (WORK / 'fonts').mkdir(exist_ok=True)
    # Reuse the site's licensed font; unpack WOFF2 for FFmpeg without changing glyphs.
    for weight in ('Medium', 'SemiBold'):
        with TTFont(ROOT / f'site/fonts/ArchiveText-{weight}.woff2') as font:
            font.flavor = None
            font.save(WORK / f'fonts/ArchiveText-{weight}.ttf')
    (WORK / 'fonts/OFL.txt').write_bytes((ROOT / 'site/fonts/OFL.txt').read_bytes())
    font_filter = 'fonts/ArchiveText-Medium.ttf'
    bold_filter = 'fonts/ArchiveText-SemiBold.ttf'
    (WORK / 'captions/disclosure.txt').write_text('AI 창작 삽화', encoding='utf-8')
    for index, (asset, side, seconds, year, title, detail) in enumerate(SCENES):
        if not (WORK / f'{asset}.png').is_file():
            raise FileNotFoundError(asset)
        for key, text in [('year', year), ('title', title), ('detail', detail)]:
            (WORK / f'captions/{index}-{key}.txt').write_text(text, encoding='utf-8')
        frames = seconds * 24
        filters = ['scale=1440:1440',
                   f"zoompan=z='min(zoom+0.00014,1.025)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=720x720:fps=24",
                   'pad=1280:720:560:0:color=0x172e4b']
        if side is not None:
            filters.insert(0, f'crop=iw/2:ih:{"iw/2" if side else "0"}:0')
        for file, size, y, color in [(f'{index}-year', 26, 158, '0xd9e3ef'),
                                     (f'{index}-title', 44, 220, 'white'),
                                     (f'{index}-detail', 22, 390, '0xe5ebf2'),
                                     ('disclosure', 16, 660, '0xd9e3ef')]:
            # Position lines separately: this font's multiline metrics leave excessive gaps.
            lines = (WORK / f'captions/{file}.txt').read_text(encoding='utf-8').splitlines()
            assert y + len(lines) * (size + 16) < 720, 'Caption exceeds the frame'
            for line_index, line in enumerate(lines):
                line_file = f'captions/{file}-{line_index}.txt'
                (WORK / line_file).write_text(line, encoding='utf-8')
                selected_font = bold_filter if file.endswith('-title') else font_filter
                filters.append(f"drawtext=fontfile='{selected_font}':textfile={line_file}:fontcolor={color}:fontsize={size}:x=48:y={y + line_index * (size + 16)}")
        filters.extend(['fade=t=in:st=0:d=0.5:color=0x172e4b',
                        f'fade=t=out:st={seconds-0.5}:d=0.5:color=0x172e4b', 'format=yuv420p'])
        run(['-i', f'{asset}.png', '-vf', ','.join(filters), '-frames:v', str(frames),
             '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', f'clip-{index:02}.mp4'])
        print(f'장면 {index + 1}/{len(SCENES)} 완료', flush=True)
    (WORK / 'clips.txt').write_text(''.join(f"file 'clip-{i:02}.mp4'\n" for i in range(len(SCENES))), encoding='ascii')
    run(['-f', 'concat', '-safe', '1', '-i', 'clips.txt', '-c', 'copy', 'film-master.mp4'])
    run(['-i', 'film-master.mp4', '-vf', 'scale=960:540:flags=lanczos', '-c:v', 'libx264', '-preset', 'slow', '-crf', '31',
         '-an', '-movflags', '+faststart', 'lee-life-pencil-preview.mp4'])
    (WORK / 'scenes.json').write_text(json.dumps(SCENES, ensure_ascii=False, indent=2), encoding='utf-8')
    run(['-ss', '58', '-i', 'lee-life-pencil-preview.mp4', '-frames:v', '1', 'poster.jpg'])
    print('영상 생성 완료: ' + str(WORK / 'lee-life-pencil-preview.mp4'))


if __name__ == '__main__':
    main()
