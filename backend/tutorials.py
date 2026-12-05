"""Scripted practice through the original Game engine, never scored or persisted."""
import random
from .games import Game, value

SEEDS={'spades':12,'hearts':18,'euchre':23,'cheat':31}

def start(kind):
    g=Game(kind,random.Random(SEEDS[kind])); g.tutorial=True
    g.tutorial_script=[]; sim=Game(kind,random.Random(SEEDS[kind]))
    # Precompute the entire demonstration before the player makes a move. No AI decisions at runtime.
    for _ in range(12 if kind=='cheat' else 12 if kind=='spades' else 9 if kind=='euchre' else 8):
        if sim.finished: break
        seat=sim.turn; legal=sim.legal_actions(seat)
        if not legal: break
        if sim.phase=='bid':
            a={'type':'bid','value':max(1,min(5,sum(c[1]=='S' and value(c)>=8 or value(c)==12 for c in sim.hands[seat])))}
        elif sim.phase=='trump': a=max(legal,key=lambda a:sum(1+value(c)/10 for c in sim.hands[seat] if c[1]==a['suit']))
        elif kind=='cheat':
            if seat==0 and sim.last_claim and not sim.last_claim['truth'] and {'type':'challenge'} in legal: a={'type':'challenge'}
            elif seat==3 and sim.last_claim and not sim.hands[sim.last_claim['seat']]: a={'type':'accept'}
            else:
                rank=sim.view(seat)['claim_rank']; plays=[a for a in legal if a['type']=='play']; matching=[a for a in plays if a['card'][0]==rank]
                a=(matching or plays or legal)[0] if seat==0 else (plays or legal)[0]
        elif sim.table:
            # Demonstrate following suit and conserving high cards when possible.
            a=min(legal,key=lambda a:sim.strength(a['card'],sim.effective_suit(sim.table[0][1])))
        else: a=max(legal,key=lambda a:value(a['card']))
        g.tutorial_script.append((seat,a)); sim.act(seat,a)
    g.tutorial_index=0
    return g

def view(g):
    idx=g.tutorial_index; total=len(g.tutorial_script)
    if idx>=total or g.finished:return {'complete':True,'step':total,'total':total,'text':'Tutorial complete! You practiced the core mechanics. Try a normal round next.'}
    seat,a=g.tutorial_script[idx]; typ=a['type']
    if typ=='bid': text=f'Bid {a["value"]} tricks. Estimate likely winners; your bid combines with your partner’s.'
    elif typ=='trump': text=f'Choose {a["suit"]} as trump. A strong trump holding improves your team’s chances; the two same-color jacks become the strongest trump cards.'
    elif typ=='challenge': text='Challenge the previous claim. Consider the evidence before calling a bluff; the wrong challenger takes the pile.'
    elif typ=='accept': text='Accept the final claim; an unchallenged empty hand wins.'
    elif g.kind=='cheat': text=f'Play the highlighted card and claim {g.view(seat)["claim_rank"]}. The claim is public but the card is hidden. '+('This is a truthful play: it reduces the risk of being caught.' if a['card'][0]==g.view(seat)['claim_rank'] else 'This is a bluff: you risk collecting the pile if challenged.') if seat==0 else 'The opponent makes a scripted claim. Watch the rank and decide whether the next claim is plausible.'
    elif g.kind=='hearts': text='Play the highlighted card. Follow the led suit when possible; avoid taking penalty cards (hearts and the queen of spades).'
    elif g.kind=='euchre': text='Play the highlighted card. Follow effective suit; remember that the left bower counts as trump. Save strong cards when a smaller legal play suffices.'
    else: text='Play the highlighted card. Follow suit if possible; trump can win when you cannot follow. Preserve strong cards when your partner is winning.'
    if seat!=0: text='Opponent or partner turn — press Continue. '+('Watch their claim; their hidden card stays private.' if g.kind=='cheat' else 'Observe their bid and think about the team target.' if typ=='bid' else 'Watch how the scripted card follows the led suit or uses trump; the winning card determines who leads next.')
    return {'complete':False,'step':idx+1,'total':total,'text':text,'action':a if seat==0 else None,'continue':seat!=0}

def advance(g,action=None):
    v=view(g)
    if v['complete']:raise ValueError('Tutorial complete.')
    seat,expected=g.tutorial_script[g.tutorial_index]
    if seat==0 and action!=expected:raise ValueError('Try the highlighted action. '+v['text'])
    if seat!=0 and action is not None:raise ValueError('Use Continue for the scripted bot turn.')
    g.act(seat,expected);g.tutorial_index+=1
