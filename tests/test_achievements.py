from types import SimpleNamespace
from backend.achievements import eligible, build_achievement_router
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import asyncio


def game(kind='euchre', finished=True):
    return SimpleNamespace(kind=kind, finished=finished, winners=[0,2], tricks=[3,0,2,0], points=[0,10,0,16],metrics=[{'successful_challenges':1}]*4,events=[{'timestamp':1}])


def test_badges():
    assert eligible(game(finished=False),0)==[]
    assert eligible(game(),0)==['Round Complete','Royal Victory','Perfect Partnership']
    assert eligible(game('hearts'),0)[-1]=='Heart of Steel'
    assert eligible(game('cheat'),0)[-1]=='Bluff Buster'
    assert eligible(game(),1)==['Round Complete']
    g=game();g.winners=[0,1,2,3];assert 'Royal Victory' not in eligible(g,0)


def test_auth_and_duplicate(monkeypatch):
    import backend.achievements as a
    g=game(); room=SimpleNamespace(code='ABC',game=g,lock=asyncio.Lock())
    def seat_for(r,token):
        if token!='ok':raise HTTPException(403,'invalid')
        return 0
    count={'prepare':0,'send':0}
    async def prepare(*args):
        count['prepare']+=1
        return {'signature':'test','status':'pending','badges':eligible(g,0)},'wire',123
    async def rpc(c,method,params):
        if method=='sendTransaction':count['send']+=1;return 'test'
        if method=='getSignatureStatuses':return {'value':[{'err':None,'confirmationStatus':'confirmed'}]}
        raise AssertionError(method)
    monkeypatch.setattr(a,'prepare',prepare);monkeypatch.setattr(a,'rpc',rpc)
    monkeypatch.setenv('SOLANA_ISSUER_KEYPAIR','mock')
    app=FastAPI();app.include_router(build_achievement_router(lambda code:room,seat_for))
    with TestClient(app) as c:
        assert c.post('/api/achievements/claim',json={'code':'ABC','token':'no'}).status_code==403
        g.finished=False
        assert c.post('/api/achievements/claim',json={'code':'ABC','token':'ok'}).status_code==409
        g.finished=True
        for _ in range(2):
            r=c.post('/api/achievements/claim',json={'code':'ABC','token':'ok'});assert r.json()['status']=='confirmed'
        assert count=={'prepare':1,'send':1}
