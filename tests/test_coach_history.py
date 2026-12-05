from types import SimpleNamespace
from backend import coach_history as h
from backend.games import Game

def fixture_round(code, profile, other=None, kind='spades'):
    g=Game(kind); g.finished=True; g.winners=[0]; g.points[0]=20; g.tricks[0]=5
    g.metrics[0]['overtakes_partner']=2
    return SimpleNamespace(code=code,game=g,players=[SimpleNamespace(bot=False,coach_profile_hash=profile),SimpleNamespace(bot=False,coach_profile_hash=other),None,None])

def test_history_isolation_and_idempotency(tmp_path,monkeypatch):
    monkeypatch.setattr(h,'ROOT',tmp_path); monkeypatch.delenv('DATABASE_URL',raising=False)
    a=fixture_round('ABC001','alice','bob'); h.save_round(a); h.save_round(a)
    a._coach_saved=False; h.save_round(a) # DB conflict prevents duplicates
    current=fixture_round('ABC002','alice','other'); ctx=h.context_for(current,0)
    assert ctx['status']=='available' and ctx['same_game_rounds']==1 and ctx['same_game_wins']==1
    assert ctx['recent_rounds'][0]['metrics']['overtakes_partner']==2
    assert h.context_for(current,1)['same_game_rounds']==0
    assert h.context_for(current,0)['same_game_rounds']==1
    assert h.context_for(fixture_round('ABC003','alice',kind='hearts'),0)['same_game_rounds']==0
    assert h.context_for(fixture_round('ABC004',None),0)['status']=='no_identity'

def test_payloads_contain_real_history():
    ctx={'status':'available','same_game_rounds':3,'same_game_wins':2,'recent_rounds':[]}
    p=h.augment({'contents':[{'parts':[{'text':'Coach'}]}]},ctx)
    assert '"same_game_rounds":3' in p['contents'][0]['parts'][0]['text']
    p=h.augment({'inputData':{'prompt':'Coach'}},ctx)
    assert '"same_game_rounds":3' in p['inputData']['prompt']
    assert '3' in h.baseline('Report',ctx)

def test_identity_hash_and_missing_identity():
    room=SimpleNamespace(players=[SimpleNamespace(bot=False)])
    def join(r,n): return {'seat':0}
    h.join(join,room,'Same name','a'*64)
    assert len(room.players[0].coach_profile_hash)==64 and room.players[0].coach_profile_hash!='a'*64

def test_report_sends_prior_round_to_gemini(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from backend import main
    import json
    monkeypatch.setattr(h,'ROOT',tmp_path)
    monkeypatch.delenv('DATABASE_URL',raising=False)
    monkeypatch.setenv('GEMINI_API_KEY','mock-key')
    monkeypatch.setenv('GEMINI_MODEL','mock-model')
    requests=[]
    class FakeClient:
        def __init__(self,*args,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): return False
        async def post(self,url,**kwargs):
            if 'generativelanguage.googleapis.com' not in url:
                raise RuntimeError('Simulated Mastra unavailable')
            requests.append(kwargs['json'])
            return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'candidates':[{'content':{'parts':[{'text':'A practice reflection.'}]}}]})
    monkeypatch.setattr(main.httpx,'AsyncClient',FakeClient)
    main.ROOMS.clear()
    try:
        with TestClient(main.app) as client:
            for index in range(2):
                session=client.post('/api/create',json={'name':'Same browser','game':'spades','coach_identity':'b'*64}).json()
                room=main.ROOMS[session['code']]
                room.game=fixture_round(session['code'],'unused').game
                response=client.post('/api/report',json={'code':session['code'],'token':session['token']})
                assert response.status_code==200
                data=response.json()
                assert data['history_status']=='available' and data['history_rounds']==index
        assert len(requests)==2
        payload=json.dumps(requests[1])
        assert 'SERVER-VERIFIED PLAYER HISTORY' in payload
        assert '\\"same_game_rounds\\":1' in payload
        assert '\\"overtakes_partner\\":2' in payload
        assert 'b'*64 not in payload
    finally:
        main.ROOMS.clear()
