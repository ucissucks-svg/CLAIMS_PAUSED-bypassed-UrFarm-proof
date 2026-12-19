import json, urllib.request, time

RPC = "https://ethereum-rpc.publicnode.com"

def rpc(method, params, retries=4, timeout=90):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.load(r)
            if "error" in d:
                raise RuntimeError(d["error"])
            return d.get("result")
        except Exception as e:
            last = e
            time.sleep(1 + i * 2)
    raise last

def batch(reqs, timeout=240):
    """reqs: list of (method, params). returns list of results in order"""
    body = json.dumps([{"jsonrpc":"2.0","id":i,"method":m,"params":p} for i,(m,p) in enumerate(reqs)]).encode()
    req = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(r.read())
    res = [None]*len(reqs)
    for o in out:
        i = o["id"]
        if "error" in o: res[i] = ("ERR", o["error"])
        else: res[i] = o.get("result")
    return res

def keccak(s):
    # tiny keccak-256 via eth_hash if present
    try:
        from eth_hash.auto import keccak as k
        return k(s if isinstance(s, bytes) else s.encode())
    except Exception:
        import sha3  # noqa
        return sha3.keccak_256(s if isinstance(s, bytes) else s.encode()).digest()

def sel(sig):
    return keccak(sig.encode()).hex()[:8]

def w(x):
    if isinstance(x, int): x = hex(x)[2:]
    return x.replace("0x","").rjust(64,"0")

def call_data(sig, *args):
    return "0x" + sel(sig) + "".join(w(a) for a in args)
