/* Shared offline engine utilities. */
(()=>{
const ranks='23456789TJQKA', suits='SHCD', symbols={S:'♠',H:'♥',C:'♣',D:'♦'};
function shuffle(a){for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a}
function deck(){return shuffle([...suits].flatMap(s=>[...ranks].map(r=>r+s)))}
function node(t,s,c){const n=document.createElement(t);if(s!==undefined)n.textContent=s;if(c)n.className=c;return n}
function card(c){return node('span',(c[0]==='T'?'10':c[0])+symbols[c[1]],'local-card'+('HD'.includes(c[1])?' red':''))}
function button(t,fn){const b=node('button',t);b.onclick=fn;return b}
function area(root,label,cards){const d=node('div',undefined,'local-hand');d.append(node('h3',label),...cards.map(card));root.append(d)}
window.JACK_LOCAL_UTILS={ranks,suits,symbols,shuffle,deck,node,card,button,area};window.JACK_LOCAL_GAMES={};
})();
