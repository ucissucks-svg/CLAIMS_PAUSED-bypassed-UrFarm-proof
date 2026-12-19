import json, glob, sys
sys.path.insert(0, '.')
from rpc_util import rpc, batch, call_data

PIN = 26654955
blockhex = hex(PIN)

vaults = json.load(open('/home/kali/ARTEX/data/tasks/19/i8184/vaults.json'))
short2full = {v.lower()[2:10]: v for v in vaults}

files = sorted(glob.glob('/home/kali/ARTEX/data/tasks/19/i8184/vault_*.json.pages'))
settled = []
for f in files:
    short = f.split('vault_')[1].split('.json')[0]
    v = short2full.get(short)
    if not v: continue
    for line in open(f):
        line = line.strip()
        if not line: continue
        d = json.loads(line)
        for it in d.get('items', []):
            dec = it.get('decoded') or {}
            abi = dec.get('abi') or {}
            if abi.get('name') == 'RedeemSettled':
                pv = {p.get('name'): p.get('value') for p in (dec.get('parameters') or [])}
                settled.append(dict(vault=v, owner=pv.get('owner'), asset=pv.get('asset'),
                                    shares=pv.get('shares'), assets=pv.get('assets'),
                                    block=int(it['block_number']) if isinstance(it['block_number'],str) else it['block_number'],
                                    tx=it['transaction_hash']))
seen=set(); s2=[]
for s in settled:
    k=(s['vault'],s['owner'],s['asset'])
    if k in seen: continue
    seen.add(k); s2.append(s)
settled=s2
print('RedeemSettled candidates:', len(settled))

ESCROW='0xd65538aEf5d13068a34Ab22FB9519889fe164C28'
CORE='0xDEF157b807e372a86728F6C28c93fc851A01e4ca'
USDC='0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48'
USDT='0xdAC17F958D2ee523a2206206994597C13D831ec7'

reqs=[]; meta=[]
def add(to, data, tag):
    reqs.append(('eth_call', [{'to': to, 'data': data}, blockhex]))
    meta.append(tag)

for s in settled:
    v,o,a = s['vault'], s['owner'], s['asset']
    add(v, call_data('claimableRedeemRequest(uint256,address)', 0, o), ('claimableRedeem', v, o, a))
    add(ESCROW, call_data('balanceOf(address,address,address)', v, a, o), ('escrowBal', v, o, a))
    add(v, call_data('pendingRedeemRequest(uint256,address)', 0, o), ('pendingRedeem', v, o, a))
    add(a, call_data('balanceOf(address)', v), ('vaultAssetBal', v, a))
add(USDC, call_data('balanceOf(address)', ESCROW), ('escrowUSDC',))
add(USDT, call_data('balanceOf(address)', ESCROW), ('escrowUSDT',))
add(CORE, call_data('globalPauseMask()'), ('globalPauseMask',))
add(CORE, call_data('permissionMask(address)', '0xA37060f68ffb503172827Eb7b925a7611165A007'), ('pauseMgrPerm',))
add(CORE, call_data('permissionMask(address)', '0xaa14D7C91935381CAD2c5eCe1e0E01b7AAdd7F77'), ('pauseMgrPerm2',))
add(CORE, call_data('escrow()'), ('coreEscrow',))
add(CORE, call_data('accountingChainId()'), ('accountingChainId',))

res = batch(reqs)
from collections import defaultdict
agg=defaultdict(list)
errs=0
for i,tag in enumerate(meta):
    r=res[i]
    if isinstance(r, tuple): val=r; errs+=1
    else: val=int(r,16) if r and r!='0x' else 0
    if tag[0] in ('claimableRedeem','escrowBal','pendingRedeem'):
        agg[tag[0]].append({'vault':tag[1],'owner':tag[2],'asset':tag[3],'value':val})
    elif tag[0]=='vaultAssetBal':
        agg[tag[0]].append({'vault':tag[1],'asset':tag[2],'value':val})
    else:
        agg[tag[0]].append({'value':val})
print('errors:', errs)

def show(name):
    print(name, agg[name])

show('globalPauseMask'); show('escrowUSDC'); show('escrowUSDT'); show('pauseMgrPerm'); show('pauseMgrPerm2'); show('coreEscrow'); show('accountingChainId')

for key in ['claimableRedeem','escrowBal','pendingRedeem']:
    nz=[x for x in agg[key] if x['value'] not in (0,) and not isinstance(x['value'],tuple)]
    print(f"\n{key} > 0: {len(nz)}/{len(agg[key])}")
    for x in nz: print(' ', x['vault'][:10], x['owner'], x['asset'][:10], x['value'])

print('\nvault asset balances (nonzero):')
for x in agg['vaultAssetBal']:
    if x['value'] and not isinstance(x['value'],tuple): print(' ', x['vault'], x['asset'], x['value'])

json.dump({'block':PIN, 'agg':agg, 'settled':settled}, open('state_scan.json','w'), indent=1)
