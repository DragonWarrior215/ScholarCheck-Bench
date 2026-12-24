import argparse
import json
from pathlib import Path
from .corpus import load


def unique(pairs):
    result = dict(pairs)
    if len(result)!=len(pairs):
        raise ValueError('duplicate JSON key')
    return result


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(required=True,dest='cmd')
    search = subs.add_parser('search')
    search.add_argument('query')
    search.add_argument('-k',type=int,default=5)
    search.add_argument('--cutoff')
    subs.add_parser('read').add_argument('paper')
    subs.add_parser('evaluate').add_argument('file',type=Path)
    args = parser.parse_args()
    try:
        db = load(getattr(args,'cutoff',None))
        if args.cmd=='search':
            output = db.search(args.query,args.k)
        elif args.cmd=='read':
            if args.paper not in db.docs:
                parser.error('unknown paper')
            output = db.docs[args.paper]
        else:
            from .evaluation import evaluate
            output = evaluate(db,json.loads(args.file.read_text(),object_pairs_hook=unique))
        print(json.dumps(output,indent=2,ensure_ascii=False))
    except (OSError,ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
