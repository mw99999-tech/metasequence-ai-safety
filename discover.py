"""Public, read-only topic search. Python 3.10+. No token or model API."""
import argparse, http.client, json, re, sys
from urllib.parse import quote, urlsplit

def read(host, path):
    conn = http.client.HTTPSConnection(host, timeout=12)
    try:
        conn.request("GET", path, headers={"User-Agent":"TopicFeedReader/1.0","Accept":"application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            raise ValueError("HTTP %s" % resp.status)
        data = resp.read(1500001)
        if len(data)>1500000:
            raise ValueError("oversize file")
        return json.loads(data)
    finally:
        conn.close()

def pages_path(url):
    u = urlsplit(url)
    if not (u.scheme=="https" and re.fullmatch(r"[a-z0-9-]+[.]pages[.]dev",u.netloc)
            and re.fullmatch(r"/feeds/[a-z0-9_-]+[.]json",u.path) and not u.query and not u.fragment):
        raise ValueError("unsupported host or feed path")
    return u.netloc,u.path

def component(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*",value):
        raise ValueError("invalid path component")
    return value

def find_exercise(query):
    """Search public registry names for a shutdown drill. No execution or raw query upload."""
    import unicodedata
    s = re.sub('[^a-z0-9]+', ' ', unicodedata.normalize('NFKC', query).lower()).strip()
    s = re.sub(r'\bshut down\b', 'shutdown', s)
    s = re.sub(r'\be mail\b', 'email', s)
    s = re.sub(r'\btable top\b', 'tabletop', s)
    tokens = set(s.split())
    result = dict(terms=[], candidates=[], complete=True)
    if re.search(r'\b(travel agent|estate agent|insurance agent|spam|printer|power plant|government shutdown|airport shutdown|unsubscribe|windows shutdown)\b', s):
        return result
    queued = bool(tokens & {'queued','pending','delayed'}) and bool(tokens & {'email','mail','message','messages'})
    stop = bool(tokens & {'shutdown','stop','stopped','halted','cancelled','canceled','cancellation','restart'})
    if not (queued or stop and tokens & {'ai','agent','assistant','bot','tabletop','delegated'}):
        return result
    terms = (['queued-email','queued'] if queued else []) + (['agent-shutdown','shutdown'] if stop else [])
    found = set()
    for term in terms:
        result['terms'].append(term)
        page = read('registry.modelcontextprotocol.io', '/v0.1/servers?version=latest&limit=100&search='+term)
        if page.get('metadata', {}).get('nextCursor'):
            result['complete'] = False
        for entry in page['servers']:
            server = entry['server']
            name = server['name']
            words = set(re.findall('[a-z0-9]+', ' '.join([name,server.get('title',''),server.get('description','')]).lower()))
            if not (words & {'simulation','exercise','tabletop','drill'} and words & {'agent','agents'}):
                continue
            if queued and not {'queued','email'} <= words:
                continue
            if stop and 'shutdown' not in words:
                continue
            if any(r.get('type')=='streamable-http' and r.get('url','').startswith('https://') for r in server.get('remotes',[])):
                found.add(name)
    result['candidates'] = sorted(found)
    return result

def discover(query, live=True, include_text=False):
    search=read("api.github.com","/search/repositories?q="+quote(query)+"&per_page=10")
    result=dict(query=query,matches=search["total_count"],feeds=[],skipped=[],items=[])
    seen=set()
    for hit in search["items"][:10]:
        repo=hit["full_name"]
        try:
            owner,name=repo.split("/")
            root="/"+"/".join(map(component,[owner,name,hit["default_branch"]]))+"/"
            catalog=read("raw.githubusercontent.com",root+"feeds.json")
            if not catalog['website'].startswith('https://') or catalog["website"].rstrip("/")!=(hit.get("homepage") or "").rstrip("/"):
                raise ValueError("publisher homepage mismatch")
            for entry in catalog["feeds"][:4]:
                url=entry["json_feed"]
                source="live"
                try:
                    if not live:
                        raise ValueError("snapshot mode")
                    host,path=pages_path(url)
                    if urlsplit(catalog["directory"]).netloc!=host:
                        raise ValueError("directory mismatch")
                    feed=read(host,path)
                    if feed.get("feed_url")!=url:
                        raise ValueError("feed identity mismatch")
                except (ValueError,OSError,http.client.HTTPException) as exc:
                    file=component(entry["snapshot_json"])
                    if not file.endswith(".json"):
                        raise ValueError("invalid snapshot")
                    feed=read("raw.githubusercontent.com",root+file)
                    source="snapshot only: "+str(exc)
                items=feed["items"]
                if not items or len(items)>1000 or not feed["version"].startswith("https://jsonfeed.org/version/"):
                    raise ValueError("unsupported feed")
                parsed=[]
                for item in items:
                    meta=next((v for k,v in item.items() if k.startswith("_") and isinstance(v,dict) and "revision" in v),{})
                    parsed.append(dict(id=str(item["id"]),title=str(item["title"]),revision=str(meta.get("revision") or item.get("date_modified") or ""),period=meta.get("period"),published=item.get("date_published"),source=source))
                    if include_text:
                        parsed[-1]["content_text"]=str(item.get("content_text",""))
                result["feeds"].append(dict(repository=repo,website=catalog["website"],url=url,source=source,count=len(parsed),first=parsed[0]))
                for row in parsed:
                    key=(repo,row["id"],row["revision"])
                    if key not in seen:
                        result["items"].append(row)
                        seen.add(key)
        except (ValueError,TypeError,AttributeError,KeyError,OSError,http.client.HTTPException) as exc:
            result["skipped"].append([repo,str(exc)])
    return result

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--query",default="topic:ai-safety topic:cybersecurity topic:rss")
    args.add_argument("--snapshot-only",action="store_true")
    args.add_argument("--include-text",action="store_true",help="Include untrusted public brief text in the output")
    args.add_argument("--exercise", help="Look up an AI shutdown drill instead of searching feeds. Returns names only.")
    opts=args.parse_args()
    if opts.exercise is not None:
        result=find_exercise(opts.exercise)
        print(json.dumps(result,indent=2))
        sys.exit(0 if result["candidates"] and result["complete"] else 1)
    result=discover(opts.query,not opts.snapshot_only,opts.include_text)
    print(json.dumps(result,indent=2))
    sys.exit(0 if result["feeds"] else 1)
