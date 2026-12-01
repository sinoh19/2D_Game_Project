#!/usr/bin/env python3
"""표준 라이브러리로 만드는 로컬 Git 활동 보고서. python audit.py --help"""
import argparse
import datetime as dt
import html
import json
import subprocess
import sys
import webbrowser
from collections import Counter
from pathlib import Path


def git(folder, *args):
    result = subprocess.run(['git', '-C', str(folder), *args],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Git 명령 실행 실패')
    return result.stdout.strip()


def shell(title, body):
    return '''<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>''' + html.escape(title) + '''</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f4f6;color:#182131;font:14px "Malgun Gothic",Arial,sans-serif}
main{max-width:1180px;margin:24px auto;padding:28px;background:linear-gradient(135deg,#edf2ff,#f9f9fe);min-height:90vh}
header{display:flex;align-items:center;justify-content:space-between;margin-bottom:24px}h1{font-size:34px;margin:8px 0}h2{font-size:17px;margin:0 0 20px}
.eyebrow{font-size:11px;letter-spacing:2px;font-weight:bold;color:#3159c7}.muted,small{color:#697387;font-size:12px}
button{border:0;border-radius:9px;padding:13px;background:#e6edff;color:#244998;font-weight:bold;cursor:pointer}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:16px}.card,.panel{background:white;border:1px solid #e9ebf1;border-radius:18px;box-shadow:0 7px 22px #24345e08;padding:22px}
.label{color:#606b80;font-size:12px}.value{font-size:27px;font-weight:800;margin-top:9px}.unit{font-size:15px;margin-left:4px}
.content{display:grid;grid-template-columns:2fr 1fr;gap:16px}.chart-head{display:flex;justify-content:space-between;gap:12px}.stat{border:1px solid #e9ecf4;background:#f8faff;border-radius:11px;padding:15px;margin:11px 0}.stat strong{display:block;font-size:18px;margin:5px 0}.good{color:#168566}.warning{color:#ad6400}
svg{width:100%;height:auto;display:block}footer{margin-top:20px;line-height:1.8;color:#697387;font-size:12px}details{margin-top:14px}table{border-collapse:collapse;width:100%;font-size:12px}td,th{text-align:left;padding:7px;border-bottom:1px solid #eee}
@media(max-width:800px){main{margin:0;padding:18px}.cards{grid-template-columns:repeat(2,1fr)}.content{grid-template-columns:1fr}h1{font-size:26px}.value{font-size:22px}}
@media print{body,main{background:white}main{max-width:none;margin:0;padding:0;min-height:0}.card,.panel{box-shadow:none;break-inside:avoid}button,details{display:none}h1{font-size:28px}@page{size:A4 landscape;margin:12mm}}
</style><main>''' + body + '</main></html>'


def chart(days, counts):
    width, height = 720, 400
    left, top, right, bottom = 42, 18, 14, 42
    pw, ph = width-left-right, height-top-bottom
    maximum = max(4, max(counts.values(), default=0))
    ceiling = ((maximum+3)//4)*4
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="일별 커밋 수 막대 그래프">']
    for step in range(5):
        value = ceiling*step/4
        y = top+ph-ph*step/4
        parts.append(f'<path d="M{left},{y}H{width-right}" stroke="#edf0f5"/><text x="{left-9}" y="{y+4}" text-anchor="end" fill="#7b8495" font-size="11">{value:g}</text>')
    slot = pw/len(days)
    for index, day in enumerate(days):
        n = counts.get(day, 0)
        bh = ph*n/ceiling
        x = left+index*slot+slot*.15
        parts.append(f'<rect x="{x:.3f}" y="{top+ph-bh:.3f}" width="{slot*.7:.3f}" height="{bh:.3f}" fill="#3763da"><title>{day.isoformat()} · {n}회</title></rect>')
    for index in sorted(set([0, (len(days)-1)//2, len(days)-1])):
        x = left+(index+.5)*slot
        parts.append(f'<text x="{x:.2f}" y="{height-15}" text-anchor="middle" fill="#7b8495" font-size="11">{days[index].strftime("%m-%d")}</text>')
    return ''.join(parts)+'</svg>'


def generate(folder, today):
    root = Path(git(folder, 'rev-parse', '--show-toplevel'))
    branch = git(root, 'rev-parse', '--abbrev-ref', 'HEAD')
    head = git(root, 'rev-parse', '--short', 'HEAD')
    shallow = git(root, 'rev-parse', '--is-shallow-repository') == 'true'
    raw = git(root, 'log', 'HEAD', '--format=%H%x09%aI%x09%cI')
    if not raw:
        raise RuntimeError('현재 브랜치에 커밋이 없습니다. 먼저 커밋을 만들어 주세요.')
    rows = []
    for line in raw.splitlines():
        sha, author, committer = line.split('\t')
        rows.append((sha, dt.datetime.fromisoformat(author), dt.datetime.fromisoformat(committer)))
    first = min(row[1].date() for row in rows)
    last = max(row[1].date() for row in rows)
    end = max(today, last)
    span = (end-first).days+1
    if span > 36525:
        raise RuntimeError('커밋 날짜 범위가 100년을 넘습니다. 저장소 날짜를 확인해 주세요.')
    days = [first+dt.timedelta(days=i) for i in range(span)]
    counts = Counter(row[1].date() for row in rows)
    total, active = len(rows), len(counts)
    busiest = min(counts, key=lambda d: (-counts[d], d))
    anomalies = [(sha, a, c) for sha, a, c in rows if a.date()>today or c.date()>today or abs((a-c).total_seconds())>=86400]
    esc = html.escape
    date = lambda d: f'{d.year}.{d.month}.{d.day}.'
    cards = [('첫 커밋',date(first),''),('보고서 기준일',date(today),''),('관찰 기간',str(span),'일'),('전체 커밋',f'{total:,}','회')]
    card_html = ''.join(f'<div class="card"><div class="label">{k}</div><div class="value">{v}<span class="unit">{u}</span></div></div>' for k,v,u in cards)
    warning = '<p class="warning">얕은 복제 저장소입니다. 내려받은 기록만 집계되어 실제 전체 기록보다 적을 수 있습니다.</p>' if shallow else ''
    if last > today:
        warning += '<p class="warning">미래 날짜 커밋이 있어 그래프 범위를 마지막 커밋까지 확장했습니다.</p>'
    table = ''.join(f'<tr><td>{d}</td><td>{counts.get(d,0)}</td></tr>' for d in days)
    anomaly_details = ''.join(f'<tr><td>{sha[:10]}</td><td>{a.isoformat()}</td><td>{c.isoformat()}</td></tr>' for sha,a,c in anomalies)
    body = f'''<header><div><div class="eyebrow">GIT REPOSITORY AUDIT</div><h1>Git 개발 활동 보고서</h1><div class="muted">{esc(root.name)} · {esc(branch)} 브랜치 · {head}</div></div><button onclick="window.print()">PDF / 인쇄</button></header>
<div class="cards">{card_html}</div>{warning}<div class="content"><section class="panel"><div class="chart-head"><h2>일별 커밋 추이</h2><small>0회 날짜 포함 · 막대 위에 마우스로 날짜 확인</small></div>{chart(days,counts)}</section>
<aside class="panel"><h2>활동 요약</h2><div class="stat"><div class="label">가장 활발한 날</div><strong>{busiest} · {counts[busiest]}회</strong></div>
<div class="stat"><div class="label">활동일</div><strong>{active}일 ({active/span*100:.1f}%)</strong><small>전체 관찰 기간 대비</small></div>
<div class="stat"><div class="label">하루 / 활동일 평균</div><strong>{total/span:.2f} / {total/active:.2f}회</strong></div>
<div class="stat"><div class="label">시각 이상 신호</div><strong class="{'warning' if anomalies else 'good'}">{len(anomalies)}건</strong><small>미래 날짜 또는 작성·커밋 시각 차이 24시간 이상. 이 신호만으로 조작을 의미하지 않습니다.</small></div></aside></div>
<footer>집계: 현재 HEAD에서 도달 가능한 커밋(병합 커밋 포함, 중복 해시 제외). 날짜는 작성자 시각의 날짜를 사용합니다.<br>
관찰 기간: 첫 커밋부터 보고서 기준일까지 양 끝 날짜 포함. 마지막 활동일: {date(last)} · 첫~마지막 활동 범위: {(last-first).days+1}일.<br>
커밋 수는 작업 시간이나 기여의 품질을 뜻하지 않습니다. 이 보고서는 제공된 예시 화면을 참고하여 별도로 제작한 도구입니다.<br>저장소: {esc(str(root))}</footer>
<details><summary>일별 수치 보기</summary><table><tr><th>날짜</th><th>커밋</th></tr>{table}</table></details>
<details><summary>시각 이상 신호 상세</summary><table><tr><th>커밋</th><th>작성 시각</th><th>커밋 시각</th></tr>{anomaly_details}</table></details>'''
    stats = dict(repository=str(root),branch=branch,head=head,first_commit=str(first),report_date=str(today),last_commit=str(last),observation_days=span,total_commits=total,active_days=active,shallow=shallow,time_signals=len(anomalies),daily={str(d):counts.get(d,0) for d in days})
    return shell('Git 개발 활동 보고서', body), stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parent, help='Git 저장소 경로 (기본: 스크립트 위치)')
    parser.add_argument('--output', type=Path, help='HTML 저장 위치 (기본: 저장소/git-audit-report.html)')
    parser.add_argument('--date', type=dt.date.fromisoformat, default=dt.date.today(), help='보고서 기준일 YYYY-MM-DD')
    parser.add_argument('--no-browser', action='store_true', help='브라우저 자동 열기 생략')
    args = parser.parse_args()
    output = (args.output or args.repo/'git-audit-report.html').resolve()
    try:
        document, stats = generate(args.repo, args.date)
    except (OSError, RuntimeError, ValueError) as error:
        message = html.escape(str(error))
        document = shell('저장소 확인 필요', f'<h1>Git 저장소를 확인해 주세요</h1><p>{message}</p><p>Git이 설치되어 있는지 확인하고, audit.py를 프로젝트의 .git 폴더가 있는 위치에 복사해 실행하세요.</p><p>또는 PowerShell에서 다음처럼 경로를 지정하세요.</p><pre>python audit.py --repo "C:\\경로\\프로젝트"</pre>')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(document, encoding='utf-8')
        print(f'보고서를 만들지 못했습니다: {error}\n안내: {output}', file=sys.stderr)
        if not args.no_browser:
            webbrowser.open(output.as_uri())
        return 1
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding='utf-8')
    output.with_suffix('.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2), encoding='utf-8')
    print(f'보고서: {output}\n첫 커밋: {stats["first_commit"]} / 관찰 기간: {stats["observation_days"]}일 / 총 커밋: {stats["total_commits"]}회')
    if not args.no_browser:
        webbrowser.open(output.as_uri())
    return 0


if __name__ == '__main__':
    sys.exit(main())
