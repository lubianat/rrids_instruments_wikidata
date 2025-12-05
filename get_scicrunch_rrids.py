import csv
import os
import time
from typing import Dict, Iterable, Optional

import requests
from requests import Session
from tqdm import tqdm

BASE_URL = "https://api.scicrunch.io/elastic/v1"
INDEX = "RIN_Tool_pr"
SCROLL_DURATION = "1m"
PAGE_SIZE = 200
DEFAULT_MAX_RESULTS: Optional[int] = None
OUTPUT_PATH = "rrid_instruments.tsv"
MIXNMATCH_OUTPUT_PATH = "rrid_instruments_mixnmatch.tsv"
FIELDNAMES = [
    "rrid",
    "identifier",
    "name",
    "description",
    "synonyms",
    "keywords",
    "landing_page",
]
MIXNMATCH_FIELDS = ["id", "name", "desc"]
MIXNMATCH_DESC_LIMIT = 255


def resolve_api_key() -> str:
    env_key = os.getenv("SCICRUNCH_API_KEY")
    if env_key:
        return env_key
    try:
        from login import API_KEY as stored_key
    except ModuleNotFoundError:
        stored_key = None
    if stored_key and stored_key != "<<YOUR API KEY>>":
        return stored_key
    raise RuntimeError("SciCrunch API key not configured")


def build_session() -> Session:
    session = requests.Session()
    session.headers.update(
        {"Content-Type": "application/json", "apikey": resolve_api_key()}
    )
    return session


def start_scroll(session: Session, query: Dict) -> Dict:
    response = session.post(
        f"{BASE_URL}/{INDEX}/_search",
        params={"scroll": SCROLL_DURATION},
        json=query,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def continue_scroll(session: Session, scroll_id: str) -> Dict:
    response = session.post(
        f"{BASE_URL}/_search/scroll",
        json={"scroll": SCROLL_DURATION, "scroll_id": scroll_id},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def stream_sources(
    query: Dict,
    max_results: Optional[int] = DEFAULT_MAX_RESULTS,
    delay: float = 0.3,
    show_progress: bool = True,
) -> Iterable[Dict]:
    session = build_session()
    response = start_scroll(session, query)
    scroll_id = response.get("_scroll_id")
    hits = response.get("hits", {}).get("hits", [])
    processed = 0
    total = max_results if max_results is not None else None
    with tqdm(total=total, unit="record", disable=not show_progress) as pbar:
        while hits and (max_results is None or processed < max_results):
            for hit in hits:
                source = hit.get("_source")
                if source is None:
                    continue
                processed += 1
                pbar.update(1)
                yield source
                if max_results is not None and processed >= max_results:
                    break

            if max_results is not None and processed >= max_results:
                break

            response = continue_scroll(session, scroll_id)
            scroll_id = response.get("_scroll_id", scroll_id)
            hits = response.get("hits", {}).get("hits", [])
            time.sleep(delay)


def pick_first(items: Iterable[Dict], key: str) -> str:
    for item in items:
        value = item.get(key)
        if value:
            return value
    return ""


def first_uri(source: Dict) -> str:
    distributions = source.get("distributions", {})
    for group in ("current", "alternate", "deprecated"):
        uri = pick_first(distributions.get(group, []), "uri")
        if uri:
            return uri
    return ""


def render_record(source: Dict) -> Dict:
    item = source.get("item", {})
    keywords = [entry.get("keyword", "") for entry in item.get("keywords", [])]
    synonyms = [entry.get("name", "") for entry in item.get("synonyms", [])]
    return {
        "rrid": source.get("rrid", {}).get("curie", ""),
        "identifier": item.get("identifier", ""),
        "name": item.get("name", ""),
        "description": item.get("description", ""),
        "synonyms": " | ".join(value for value in synonyms if value),
        "keywords": " | ".join(value for value in keywords if value),
        "landing_page": first_uri(source),
    }


def build_query(page_size: int = PAGE_SIZE) -> Dict:
    return {
        "size": page_size,
        "query": {
            "bool": {
                "filter": [{"term": {"item.types.name": "instrument"}}],
            }
        },
        "aggs": {
            "Resource Type": {
                "terms": {
                    "field": "item.types.name.aggregate",
                    "size": 200,
                }
            },
            "Keywords": {"terms": {"field": "item.keywords.keyword", "size": 200}},
        },
    }


def write_tsv(
    path: str = OUTPUT_PATH,
    max_results: Optional[int] = DEFAULT_MAX_RESULTS,
    show_progress: bool = True,
) -> None:
    query = build_query()
    sources = stream_sources(
        query, max_results=max_results, show_progress=show_progress
    )
    with open(path, "w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDNAMES, delimiter="\t")
        writer.writeheader()
        for source in sources:
            writer.writerow(render_record(source))


def trim(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit]


def render_mixnmatch(row: Dict) -> Dict:
    desc = row.get("description", "")
    if not desc:
        desc = row.get("keywords", "")

    wikidata_rrid = row.get("rrid") or row.get("identifier") or ""
    return {
        "id": wikidata_rrid.replace("RRID:", ""),
        "name": row.get("name") or "",
        "desc": trim(desc, MIXNMATCH_DESC_LIMIT),
    }


def write_mixnmatch_tsv(
    source_path: str = OUTPUT_PATH,
    target_path: str = MIXNMATCH_OUTPUT_PATH,
    show_progress: bool = True,
) -> None:
    with open(source_path, "r", encoding="utf-8") as source_file:
        reader = csv.DictReader(source_file, delimiter="\t")
        with open(target_path, "w", encoding="utf-8", newline="") as target_file:
            writer = csv.DictWriter(
                target_file, fieldnames=MIXNMATCH_FIELDS, delimiter="\t"
            )
            writer.writeheader()
            rows = list(reader)
            iterator = tqdm(rows, unit="record", disable=not show_progress)
            for row in iterator:
                writer.writerow(render_mixnmatch(row))


if __name__ == "__main__":
    write_tsv()
    write_mixnmatch_tsv()
