from pathlib import Path
import json, zipfile, argparse
from scholarcheck.real import load
from scholarcheck.evaluation import evaluate

base = Path(__file__).resolve().parents[1] / 'real'
d = base / 'batches/D'


def read(p):
    return json.loads(p.read_text(encoding='utf8'))


def check():
    db = load()
    for f, n in [('reference', 8), ('wrong', 0)]:
        result = evaluate(db, read(d / f'examples/{f}.json'), d)
        assert result['passed'] == n and len(result['results']) == 8
        for row in result['results'].values():
            assert (
                row['paper_ok']
                and row['evidence_ok']
                and row['axis_accuracy'] == (1 if n else 0.75)
            )
        print(f, n, '/ 8')
    tasks = read(base / 'tasks/public.json')
    chosen = [next(t for t in tasks if t['id'] == i) for i in ('A101', 'D104', 'E101')]
    target = base.parent / 'runs/D-smoke.zip'
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in ['FORMAT.md', 'manifest.json', 'papers.jsonl']:
            z.write(base / name, name)
        z.writestr('public.json', json.dumps(chosen, ensure_ascii=False))
    with zipfile.ZipFile(target) as z:
        assert set(z.namelist()) == {
            'FORMAT.md',
            'manifest.json',
            'papers.jsonl',
            'public.json',
        }
        assert [t['type'] for t in json.loads(z.read('public.json'))] == [
            'retrieval',
            'idea',
            'citation',
        ]
    print('public smoke bundle verified')


def score(file):
    data = read(file)
    if set(data) != {'A101', 'D104', 'E101'}:
        raise ValueError('Expected A101, D104 and E101')
    result = evaluate(load(), data, base)['results']
    print(json.dumps({i: result[i] for i in data}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--score', type=Path)
    args = parser.parse_args()
    if args.score:
        score(args.score)
    else:
        check()
