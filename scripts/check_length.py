"""Check the effective character count of each 15-second prompt window."""

import argparse
import re
from fractions import Fraction
from pathlib import Path


STAMP = r"[0-9]+:[0-5][0-9](?:\.[0-9]+)?"
WINDOW = re.compile(rf"^【时段[ \t]+({STAMP})[–—-]({STAMP})】[ \t]*$", re.M)
BLOCK = re.compile(r"^```text[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)


def seconds(stamp):
    minutes, rest = stamp.split(':')
    return int(minutes) * 60 + Fraction(rest)


def check(text, duration):
    if duration <= 0:
        raise ValueError('时长必须大于零')
    spans = list(WINDOW.finditer(text))
    offset = 0
    start = Fraction(0)
    counts = []
    for match in [*spans, None]:
        end = min(start + 15, duration)
        if match:
            declared = tuple(map(seconds, match.groups()))
            if end == duration or declared != (end, min(end + 15, duration)):
                raise ValueError(f'时段标记与指定时长或顺序不符：{match[0]}')
        elif end < duration:
            raise ValueError(f'缺少从第 {end} 秒开始的时段标记，不能用总字数代替逐窗验收')
        body = text[offset:match.start() if match else None]
        if '【时段' in body:
            raise ValueError('时段标记格式错误，应独占一行，如【时段 00:15.0–00:30.0】')
        count = sum(c.isalnum() for c in re.sub(STAMP, '', body))
        low = -(-(end - start) * 5000 // 15)
        high = (end - start) * 8000 // 15
        counts.append((start, end, count, low, high))
        if match:
            offset = match.end()
            start = end
    return counts


def main():
    parser = argparse.ArgumentParser(description='逐条检查视频提示词每 15 秒的有效字数')
    parser.add_argument('file', type=Path, help='UTF-8 纯文本或含 text 围栏的 Markdown 文件')
    parser.add_argument('seconds', type=Fraction, nargs='+', help='按代码框顺序指定每条视频的秒数')
    args = parser.parse_args()
    try:
        text = args.file.read_text(encoding='utf-8-sig')
        blocks = BLOCK.findall(text) if '```' in text else [text]
        if len(blocks) != len(args.seconds) or text.count('```') != 2 * len(blocks) and '```' in text:
            raise ValueError('每条视频需一个闭合的 text 代码框，且与时长参数一一对应')
        passed = True
        for i, (body, duration) in enumerate(zip(blocks, args.seconds), 1):
            for start, end, count, low, high in check(body, duration):
                ok = low <= count <= high
                passed &= ok
                print(f'视频 {i} | {float(start):g}-{float(end):g} 秒 | {count} 字 | '
                      f'要求 {low}-{high} | {"通过" if ok else "需修改"}')
        return 0 if passed else 1
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
