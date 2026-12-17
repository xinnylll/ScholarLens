"""Create the immutable, reduced OpenAlex snapshot. Run from the project root."""

import requests, gzip, json, hashlib, time, datetime, sys
from pathlib import Path

url = "https://api.openalex.org/works"
params = {
    "filter": "doi_starts_with:10.1109/tvcg.,publication_year:2019-2024,type:article",
    "select": "id,title,publication_year,doi,authorships,cited_by_count,primary_topic,referenced_works",
    "sort": "publication_year:asc,cited_by_count:desc",
    "per_page": 100,
}


def uid(obj):
    return (obj or "").split("/")[-1]


def compact(p):
    people = []
    for a in p["authorships"]:
        x = a["author"]
        people.append(
            [
                uid(x["id"]),
                x["display_name"],
                [
                    [uid(i["id"]), i["display_name"], i.get("country_code")]
                    for i in a["institutions"]
                    if i["id"]
                ],
            ]
        )
    return [
        uid(p["id"]),
        p["title"],
        p["publication_year"],
        p["doi"],
        p["cited_by_count"],
        (p["primary_topic"] or {}).get("display_name"),
        people,
        [uid(i) for i in p["referenced_works"]],
    ]


def main():
    session = requests.Session()
    page = 1
    rows = {}
    dest = Path("data")
    cache = Path(".cache/openalex")
    cache.mkdir(exist_ok=True, parents=True)
    for _ in range(100):
        chunk = cache / f"{page}.json"
        if chunk.exists():
            count, batch = json.loads(chunk.read_text("utf-8"))
        else:
            for i in range(4):
                try:
                    r = session.get(url, params={**params, "page": page}, timeout=45)
                    if r.status_code == 400:
                        sys.exit(r.text[:500])
                    r.raise_for_status()
                    break
                except requests.RequestException:
                    if i == 3:
                        raise
                    time.sleep(2**i)
            count = r.json()["meta"]["count"]
            batch = list(map(compact, r.json()["results"]))
            chunk.write_text(json.dumps([count, batch]), encoding="utf-8")
        rows.update({p[0]: p for p in batch})
        print(page, len(rows), count, flush=True)
        if page * 100 >= count or len(batch) < 100:
            break
        page += 1
    assert len(rows) >= count * 0.99 and len(rows) > 500
    payload = json.dumps(list(rows.values()), separators=(",", ":"), ensure_ascii=False).encode()
    file = dest / "works.json.gz"
    file.write_bytes(gzip.compress(payload, mtime=0))
    meta = dict(
        url=url,
        params=params,
        retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        reported=count,
        records=len(rows),
        sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
        license="OpenAlex CC0",
    )
    (dest / "snapshot.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
