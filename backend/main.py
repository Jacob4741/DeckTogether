import asyncio, base64, os, secrets, time, json, sqlite3
from pathlib import Path
from dataclasses import dataclass, field
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from pydantic import BaseModel
from dotenv import load_dotenv
import httpx
from .games import Game, GAMES, LESSONS

ROOT=Path(__file__).resolve().parent.parent
load_dotenv(ROOT/'.env')
app=FastAPI(title='DeckTogether')
origins=os.getenv('FRONTEND_ORIGINS','http://localhost:8000,http://127.0.0.1:8000').split(',')
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_methods=['GET','POST'],allow_headers=['*'])
ROOMS={}

@dataclass
class Player:
    name:str
    token:str=field(default_factory=lambda:secrets.token_urlsafe(24))
    bot:bool=False
    ws:object=None

@dataclass
class Room:
    code:str
    kind:str
    difficulty:str
    public:bool=False
    players:list=field(default_factory=lambda:[None]*4)
    game:object=None
    chat:list=field(default_factory=list)
    lock:asyncio.Lock=field(default_factory=asyncio.Lock)
    bot_task:object=None
    reports:dict=field(default_factory=dict)
    audio:dict=field(default_factory=dict)
    voice_calls:dict=field(default_factory=dict)
    saved:bool=False
    host:int=0

class Join(BaseModel):
    name:str='Player'
    game:str='spades'
    difficulty:str='medium'
    code:str=''
    public:bool=False
class Auth(BaseModel):
    code:str
    token:str
class Voice(Auth):
    event:int|None=None
class AskJack(BaseModel):
    message:str
    playerName:str='Player'
    gameKind:str|None=None
    code:str|None=None
    token:str|None=None


def get_room(code):
    r=ROOMS.get(code.strip().upper())
    if not r: raise HTTPException(404,'Room not found')
    return r

def seat_for(r,token):
    for i,p in enumerate(r.players):
        if p and not p.bot and secrets.compare_digest(p.token,token): return i
    raise HTTPException(403,'Invalid player token')

def join_room(r,name):
    if r.game or None not in r.players: raise HTTPException(409,'Room has started or is full')
    i=r.players.index(None); p=Player(name.strip()[:25] or 'Player'); r.players[i]=p
    return dict(code=r.code,token=p.token,seat=i)

async def broadcast(r):
    for i,p in enumerate(r.players):
        if p and p.ws:
            try:
                await p.ws.send_json(dict(type='state',code=r.code,kind=r.kind,difficulty=r.difficulty,public=r.public,seat=i,host=r.host,
                    players=[dict(name=x.name,bot=x.bot,online=bool(x.ws) or x.bot) if x else None for x in r.players],
                    game=r.game.view(i) if r.game else None,chat=r.chat[-40:]))
            except Exception: p.ws=None

def save_events(r):
    if r.saved or not r.game or not r.game.finished: return
    url=os.getenv('DATABASE_URL','')
    rows=[(r.code,e['seq'],e['timestamp'],r.kind,json.dumps(e)) for e in r.game.events]
    try:
        if url:
            import psycopg
            with psycopg.connect(url,connect_timeout=4) as db:
                db.execute('CREATE TABLE IF NOT EXISTS game_events (room TEXT, seq INTEGER, recorded_at DOUBLE PRECISION, game TEXT, payload TEXT, PRIMARY KEY(room,seq))')
                with db.cursor() as cur: cur.executemany('INSERT INTO game_events VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',rows)
        else:
            with sqlite3.connect(ROOT/'games.sqlite3') as db:
                db.execute('CREATE TABLE IF NOT EXISTS game_events (room TEXT, seq INTEGER, recorded_at REAL, game TEXT, payload TEXT, PRIMARY KEY(room,seq))')
                db.executemany('INSERT OR IGNORE INTO game_events VALUES (?,?,?,?,?)',rows)
        r.saved=True
    except Exception as exc: print('Event persistence failed:',type(exc).__name__)

async def bot_loop(r):
    while True:
        await asyncio.sleep(.55)
        async with r.lock:
            g=r.game
            if not g or g.finished or not r.players[g.turn].bot: return
            g.act(g.turn,g.bot_action(g.turn,r.difficulty)); await broadcast(r)
            if g.finished: await asyncio.to_thread(save_events,r)

def schedule_bots(r):
    if r.game and not r.game.finished and r.players[r.game.turn].bot and (not r.bot_task or r.bot_task.done()):
        r.bot_task=asyncio.create_task(bot_loop(r))

@app.get('/api/health')
def health():
    return {
        'ok': True,
        'mastra': bool(os.getenv('MASTRA_URL', 'http://localhost:4111')),
        'gemini': bool(os.getenv('GEMINI_API_KEY') and os.getenv('GEMINI_MODEL')),
        'elevenlabs': bool(os.getenv('ELEVENLABS_API_KEY') and os.getenv('ELEVENLABS_VOICE_ID')),
        'tiger_data': bool(os.getenv('DATABASE_URL')),
    }

@app.post('/api/create')
async def create(req:Join):
    if req.game not in GAMES or req.difficulty not in ('easy','medium','hard'): raise HTTPException(400,'Invalid game or difficulty')
    if len(ROOMS)>=300: raise HTTPException(503,'Demo server room limit reached')
    code=secrets.token_hex(3).upper()
    while code in ROOMS: code=secrets.token_hex(3).upper()
    r=Room(code,req.game,req.difficulty,req.public); ROOMS[code]=r
    return join_room(r,req.name)

@app.post('/api/join')
async def join(req:Join):
    r=get_room(req.code)
    async with r.lock:
        result=join_room(r,req.name); await broadcast(r); return result

@app.post('/api/match')
async def match(req:Join):
    for r in list(ROOMS.values()):
        if r.public and r.kind==req.game and r.difficulty==req.difficulty:
            async with r.lock:
                if not r.game and None in r.players:
                    result=join_room(r,req.name); await broadcast(r); return result
    req.public=True; return await create(req)

@app.websocket('/ws/{code}')
async def socket(ws:WebSocket,code:str):
    await ws.accept(); r=None; p=None
    try:
        if ws.headers.get('origin') and ws.headers.get('origin') not in origins:
            await ws.close(code=1008); return
        auth=await asyncio.wait_for(ws.receive_json(),10)
        r=get_room(code); i=seat_for(r,str(auth.get('token',''))); p=r.players[i]
        async with r.lock:
            if p.ws and p.ws is not ws: await p.ws.close(code=1000)
            p.ws=ws; await broadcast(r)
        while True:
            msg=await ws.receive_json()
            if not isinstance(msg,dict): continue
            async with r.lock:
                try:
                    typ=msg.get('type')
                    if typ=='start':
                        if i!=r.host or r.game: raise ValueError('Only the host can start a waiting room.')
                        for k,x in enumerate(r.players):
                            if x is None:r.players[k]=Player(f'Bot {k+1}',bot=True)
                        r.game=Game(r.kind)
                    elif typ=='move':
                        if not r.game: raise ValueError('Start the game first.')
                        r.game.act(i,msg.get('action'))
                    elif typ=='chat':
                        text=str(msg.get('text','')).strip()[:240]
                        if text:r.chat.append(dict(name=p.name,text=text)); r.chat=r.chat[-40:]
                    elif typ=='leave':
                        if not r.game:
                            r.players[i]=None
                            active=[k for k,x in enumerate(r.players) if x and not x.bot]
                            if active:r.host=active[0] if i==r.host else r.host
                            else:ROOMS.pop(r.code,None)
                        elif not r.game.finished:
                            r.players[i]=Player(f'Bot {i+1}',bot=True)
                        await broadcast(r); schedule_bots(r); break
                    else: raise ValueError('Unknown action.')
                    await broadcast(r); schedule_bots(r)
                    if r.game and r.game.finished: await asyncio.to_thread(save_events,r)
                except ValueError as exc: await ws.send_json(dict(type='error',message=str(exc)))
    except (HTTPException,asyncio.TimeoutError):
        await ws.close(code=1008)
    except WebSocketDisconnect: pass
    finally:
        if r and p and p.ws is ws:
            async with r.lock:
                p.ws=None; await broadcast(r)


def base_report(r,i):
    g=r.game; m=g.metrics[i]; won=i in g.winners
    lead='You were among the winners.' if won else 'You finished the game; use this round as practice.'
    if g.kind in ('spades','euchre'):
        note=f'Your partner was already winning on {m["partner_already_winning"]} of your turns; you overtook them {m["overtakes_partner"]} times. Overtaking is sometimes necessary, so review the context rather than treating this as a mistake count.'
        lesson='Comparative advantage and vision: look for chances to preserve useful cards when your teammate is already in a strong position.'
    elif g.kind=='hearts':
        note=f'You captured {g.tricks[i]} tricks and finished with {g.points[i]} penalty points under this round’s scoring rules.'
        lesson='Knowledge: observe which cards have been played, then adapt as new information arrives.'
    else:
        note=f'You made {m["challenges"]} challenges, {m["successful_challenges"]} of which identified a bluff. Bluffing is part of this game, not a measure of real-life honesty.'
        lesson='Knowledge: distinguish evidence from assumptions before challenging a claim.'
    return f'{lead}\n\n{note}\n\n{lesson}\n\nNext round: choose one tactic to test, then reflect on its outcome.'

@app.post('/api/report')
async def report(req:Auth):
    r=get_room(req.code); i=seat_for(r,req.token)
    if not r.game or not r.game.finished: raise HTTPException(409,'Finish the game first')
    async with r.lock:
        if not r.saved:
            await asyncio.to_thread(save_events,r)
        if i in r.reports: return r.reports[i]
        text=base_report(r,i); source='Rule-based coach'
        key_decisions=[]; pbm_principles=[]; learning_goal=''; history_comparison=None; verified=False
        g=r.game

        mastra_url=os.getenv('MASTRA_URL','http://localhost:4111').rstrip('/')
        mastra_ok=False
        if mastra_url:
            payload={
                'inputData':{
                    'roomCode':r.code,
                    'gameKind':g.kind,
                    'seat':i,
                    'playerName':r.players[i].name if r.players[i] else f'Seat {i+1}',
                    'metrics':g.metrics[i],
                    'points':g.points,
                    'tricks':g.tricks,
                    'winners':g.winners,
                    'baseline':text,
                    'fallbackEvents':g.events[-100:],
                }
            }
            try:
                async with httpx.AsyncClient(timeout=65) as c:
                    res=await c.post(f'{mastra_url}/api/workflows/postGameWorkflow/start-async',json=payload)
                    res.raise_for_status()
                    body=res.json()
                    result=body.get('result',body)
                    if result.get('text'):
                        text=result['text'][:3500]
                        key_decisions=result.get('keyDecisions',[])
                        pbm_principles=result.get('pbmPrinciples',[])
                        learning_goal=result.get('learningGoal','')
                        history_comparison=result.get('historyComparison')
                        verified=bool(result.get('verified',False))
                        if learning_goal and learning_goal.lower() not in text.lower():
                            text=f'{text}\n\nSaved Learning Goal: {learning_goal}'[:3500]
                        parts=['Mastra (4 Agents)']
                        if result.get('historySource')=='tiger_data' or result.get('goalSaved'): parts.append('Tiger Data')
                        if result.get('usedGemini'): parts.append('Gemini' + (' Verified' if verified else ''))
                        if result.get('audioGenerated') and result.get('audioBase64'):
                            r.audio[('report',i)]=base64.b64decode(result['audioBase64'])
                            parts.append('ElevenLabs')
                        source=' → '.join(parts)
                        mastra_ok=True
            except Exception as exc:
                print('Mastra fallback:',type(exc).__name__,exc)

        if not mastra_ok:
            key=os.getenv('GEMINI_API_KEY'); model=os.getenv('GEMINI_MODEL')
            if key and model:
                prompt=('You are an educational card game coach. Give 3 short actionable paragraphs: observation, PBM connection, next-round experiment. Use only the supplied evidence; do not invent moves or infer personality, and distinguish game bluffing from real-life honesty. '
                        +json.dumps(dict(game=g.kind,seat=i,metrics=g.metrics[i],points=g.points,tricks=g.tricks,winners=g.winners,events=g.events[-100:],baseline=text)))
                try:
                    async with httpx.AsyncClient(timeout=20) as c:
                        res=await c.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',headers={'x-goog-api-key':key},json={'contents':[{'parts':[{'text':prompt}]}]}); res.raise_for_status()
                        answer=' '.join(p['text'] for p in res.json()['candidates'][0]['content']['parts'] if 'text' in p and not p.get('thought'))
                        if answer.strip(): text=answer[:3500]; source='Gemini (direct fallback)'
                except Exception as exc: print('Gemini fallback:',type(exc).__name__)

        r.reports[i]=dict(
            text=text,source=source,metrics=g.metrics[i],won=i in g.winners,game=g.kind,room=r.code,
            keyDecisions=key_decisions,pbmPrinciples=pbm_principles,learningGoal=learning_goal,
            historyComparison=history_comparison,verified=verified,
        )
        return r.reports[i]

@app.post('/api/ask-jack')
async def ask_jack(req:AskJack):
    msg=req.message.strip()[:800]
    if not msg: raise HTTPException(400,'Message is required')
    player_name=req.playerName.strip()[:40] or 'Player'

    live_context=''
    if req.code and req.token:
        r=ROOMS.get(req.code.strip().upper())
        if r and r.game:
            try:
                i=seat_for(r,req.token)
                player_name=r.players[i].name if r.players[i] else player_name
                live_context='\nLive game state: '+json.dumps(dict(game=r.kind,view=r.game.view(i)))[:1500]
            except HTTPException:
                pass

    prompt=f'Player name: {player_name}\nSelected game: {req.gameKind or "any"}{live_context}\n\nQuestion: {msg}'
    mastra_url=os.getenv('MASTRA_URL','http://localhost:4111').rstrip('/')

    if mastra_url:
        try:
            async with httpx.AsyncClient(timeout=45) as c:
                res=await c.post(
                    f'{mastra_url}/api/agents/jackAssistantAgent/generate',
                    json={'messages':[{'role':'user','content':prompt}],'maxSteps':5},
                )
                res.raise_for_status()
                body=res.json()
                reply=(body.get('text') or '').strip()
                tools_used=[]
                for tc in body.get('toolCalls',[]) or []:
                    name=tc.get('toolName') or tc.get('name')
                    if name and name not in tools_used: tools_used.append(name)
                for step in body.get('steps',[]) or []:
                    for tc in step.get('toolCalls',[]) or []:
                        name=tc.get('toolName') or tc.get('name')
                        if name and name not in tools_used: tools_used.append(name)
                if reply:
                    return dict(reply=reply[:3500],toolsUsed=tools_used,source='Mastra Ask Jack')
        except Exception as exc:
            print('Ask Jack Mastra fallback:',type(exc).__name__,exc)

    key=os.getenv('GEMINI_API_KEY'); model=os.getenv('GEMINI_MODEL')
    if key and model:
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                res=await c.post(
                    f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                    headers={'x-goog-api-key':key},
                    json={'contents':[{'parts':[{'text':'You are Jack, a friendly card-game and Principle-Based Management coach for Spades, Euchre, Hearts, and BS. '+prompt}]}]},
                )
                res.raise_for_status()
                answer=' '.join(p['text'] for p in res.json()['candidates'][0]['content']['parts'] if 'text' in p and not p.get('thought'))
                if answer.strip():
                    return dict(reply=answer[:3500],toolsUsed=[],source='Gemini (direct fallback)')
        except Exception as exc:
            print('Ask Jack Gemini fallback:',type(exc).__name__)

    return dict(
        reply='I am Jack, your card-game coach! Start the Mastra server to unlock full Tiger Data history analysis, or ask about Spades, Euchre, Hearts, BS, or PBM.',
        toolsUsed=[],
        source='Rule-based fallback',
    )

@app.post('/api/voice')
async def voice(req:Voice):
    r=get_room(req.code); i=seat_for(r,req.token)
    key=os.getenv('ELEVENLABS_API_KEY'); vid=os.getenv('ELEVENLABS_VOICE_ID')
    if not key or not vid: raise HTTPException(503,'ElevenLabs not configured')
    if req.event is None:
        if i not in r.reports: raise HTTPException(409,'Generate the report first')
        text=r.reports[i]['text']; cache_key=('report',i)
    else:
        if not r.game: raise HTTPException(409,'No active game')
        e=next((e for e in r.game.events if e['seq']==req.event),None)
        if not e: raise HTTPException(404,'Event not found')
        text=e['text'];cache_key=('event',req.event)
    async with r.lock:
        if cache_key in r.audio:return Response(r.audio[cache_key],media_type='audio/mpeg')
        if r.voice_calls.get(i,0)>=25:raise HTTPException(429,'Voice demo limit reached for this room')
        r.voice_calls[i]=r.voice_calls.get(i,0)+1
    try:
        async with httpx.AsyncClient(timeout=25) as c:
            res=await c.post(f'https://api.elevenlabs.io/v1/text-to-speech/{vid}',headers={'xi-api-key':key,'Accept':'audio/mpeg'},json={'text':text[:3500],'model_id':os.getenv('ELEVENLABS_MODEL','eleven_multilingual_v2')});res.raise_for_status()
    except Exception:raise HTTPException(502,'ElevenLabs request failed')
    r.audio[cache_key]=res.content;return Response(res.content,media_type='audio/mpeg')

app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')